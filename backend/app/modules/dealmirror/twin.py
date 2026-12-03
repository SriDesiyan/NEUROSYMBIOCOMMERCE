"""DealMirror — Negotiation Digital Twin powered by bounded PUCT Monte Carlo Tree Search.

Constructs a computational twin of the live negotiation state, runs deterministic-seed
counterfactual rollouts over MotiveMap's probabilistic buyer posterior, evaluates all
RuleSeal-approved actions, and outputs an inspectable search tree + best decision.
"""

from __future__ import annotations

import math
import random
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from app.core.types import BuyerBelief, CandidateAction
from app.modules.marginpilot.optimizer import MarginPilotOptimizer
from app.modules.motivemap.estimator import BuyerParticle


@dataclass
class TwinNode:
    """Search node in the DealMirror Negotiation Digital Twin."""

    node_id: str
    node_type: str  # "root" | "seller_action" | "buyer_response" | "terminal"
    label: str
    round_num: int
    price_total: int = 0
    prior_prob: float = 1.0
    visit_count: int = 0
    total_reward: float = 0.0
    total_sq_reward: float = 0.0
    accept_count: int = 0
    deadlock_count: int = 0
    expected_profit: float = 0.0
    policy_valid: bool = True
    selected: bool = False
    pruned_reason: Optional[str] = None
    action_ref: Optional[CandidateAction] = None
    children: List["TwinNode"] = field(default_factory=list)

    @property
    def avg_reward(self) -> float:
        return self.total_reward / self.visit_count if self.visit_count > 0 else 0.0

    @property
    def std_reward(self) -> float:
        if self.visit_count <= 1:
            return 0.0
        mean = self.avg_reward
        var = max(0.0, (self.total_sq_reward / self.visit_count) - (mean * mean))
        return math.sqrt(var)

    @property
    def accept_prob(self) -> float:
        return self.accept_count / self.visit_count if self.visit_count > 0 else 0.0

    @property
    def deadlock_prob(self) -> float:
        return self.deadlock_count / self.visit_count if self.visit_count > 0 else 0.0


class DealMirrorTwin:
    """CPU-fast bounded PUCT MCTS Negotiation Digital Twin."""

    def __init__(
        self,
        marginpilot: MarginPilotOptimizer,
        num_simulations: int = 96,
        max_depth: int = 4,
        exploration_c: float = 0.85,
        decision_budget_ms: int = 300,
    ):
        self.marginpilot = marginpilot
        self.num_simulations = num_simulations
        self.max_depth = max_depth
        self.exploration_c = exploration_c
        self.decision_budget_ms = decision_budget_ms

    def plan(
        self,
        negotiation_id: str,
        active_lines: Dict[str, int],
        round_num: int,
        max_rounds: int,
        belief: BuyerBelief,
        particles: List[BuyerParticle],
        last_seller_offer: Optional[List[Dict[str, Any]]],
        last_valid_buyer_bid: Optional[List[Dict[str, Any]]],
        last_buyer_bid_is_exact: bool,
        observed_history: List[Dict[str, Any]],
        seed: int = 42,
    ) -> Tuple[CandidateAction, List[CandidateAction], Dict[str, Any]]:
        """Run bounded counterfactual MCTS and return (best_action, ranked_candidates, twin_snapshot)."""
        t0 = time.perf_counter()
        valid_candidates, pruned_candidates = self.marginpilot.generate_candidates(
            active_lines=active_lines,
            round_num=round_num,
            belief=belief,
            last_seller_offer=last_seller_offer,
            last_valid_buyer_bid=last_valid_buyer_bid,
            last_buyer_bid_is_exact=last_buyer_bid_is_exact,
        )

        # Trivial fast-path: single action (e.g., all items out of stock)
        if len(valid_candidates) == 1:
            only = valid_candidates[0]
            only.visit_count = 1
            snapshot = self._build_snapshot(
                negotiation_id=negotiation_id,
                round_num=round_num,
                observed_history=observed_history,
                root=None,
                selected=only,
                ranked=[only],
                pruned=pruned_candidates,
                simulations_run=1,
                elapsed_ms=(time.perf_counter() - t0) * 1000.0,
            )
            return only, [only], snapshot

        fin = self.marginpilot.basket_financials(active_lines)
        total_list = max(1, fin["total_list"])
        total_floor = fin["total_floor"]
        potential = max(1, fin["potential_profit"])

        root = TwinNode(
            node_id="root",
            node_type="root",
            label=f"Round {round_num} State",
            round_num=round_num,
            price_total=total_list,
        )
        for cand in valid_candidates:
            root.children.append(
                TwinNode(
                    node_id=f"cand_{cand.action_id}",
                    node_type="seller_action",
                    label=cand.label,
                    round_num=round_num,
                    price_total=cand.total_price,
                    prior_prob=cand.prior_prob,
                    action_ref=cand,
                )
            )

        rng = random.Random(hash((negotiation_id, round_num, seed)) & 0xFFFFFFFF)
        effective_particles = particles if particles else [
            BuyerParticle("unpredictable", 0.82, 0.62, 10, 1.3, True, 1.0)
        ]
        cum_weights: List[float] = []
        acc = 0.0
        for p in effective_particles:
            acc += p.weight
            cum_weights.append(acc)

        sims_run = 0
        budget_s = self.decision_budget_ms / 1000.0

        for sim_idx in range(self.num_simulations):
            if sim_idx > 24 and (time.perf_counter() - t0) > budget_s:
                break
            sims_run += 1

            # 1. Sample latent buyer particle from MotiveMap posterior
            particle = self._sample_particle(effective_particles, cum_weights, rng)

            # 2. PUCT selection at root across RuleSeal-valid actions
            child = self._select_puct_child(root)
            cand = child.action_ref
            assert cand is not None

            # 3. Simulate multi-round trajectory from selected seller action
            reward, is_deal, is_deadlock, outcome_label, extra_rounds = self._simulate_rollout(
                cand=cand,
                particle=particle,
                round_num=round_num,
                max_rounds=max_rounds,
                total_list=total_list,
                total_floor=total_floor,
                fin=fin,
                rng=rng,
            )

            # 4. Record simulated buyer response branch on the tree (for visual Digital Twin)
            self._record_buyer_outcome_child(child, outcome_label, round_num, reward, is_deal, is_deadlock)

            # 5. Backpropagate statistics
            root.visit_count += 1
            root.total_reward += reward
            root.total_sq_reward += reward * reward

            child.visit_count += 1
            child.total_reward += reward
            child.total_sq_reward += reward * reward
            if is_deal:
                child.accept_count += 1
            if is_deadlock:
                child.deadlock_count += 1

        # Aggregate MCTS results back onto CandidateAction objects & select best via MarginPilot
        for child in root.children:
            cand = child.action_ref
            assert cand is not None
            cand.visit_count = child.visit_count
            cand.accept_prob = child.accept_prob if cand.strategy != "walk_away" else 0.0
            cand.deadlock_risk = child.deadlock_prob
            cand.uncertainty = child.std_reward
            cand.expected_value = child.avg_reward
            cand.expected_profit = child.avg_reward * potential if cand.strategy != "walk_away" else 0.0
            extra_r = 0.0 if cand.strategy in ("accept", "walk_away") else min(3.0, max(0.0, (max_rounds - round_num) * 0.35))
            cand.utility_score = self.marginpilot.score_utility(
                expected_value=child.avg_reward,
                deadlock_risk=0.0,  # already incorporated inside rollout terminal payoff (-0.25)
                uncertainty=child.std_reward,
                expected_extra_rounds=extra_r,
            )

        ranked = sorted(
            valid_candidates,
            key=lambda c: (c.utility_score, c.visit_count, c.value_if_accepted),
            reverse=True,
        )
        best = ranked[0]
        for child in root.children:
            if child.action_ref and child.action_ref.action_id == best.action_id:
                child.selected = True
                break

        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        snapshot = self._build_snapshot(
            negotiation_id=negotiation_id,
            round_num=round_num,
            observed_history=observed_history,
            root=root,
            selected=best,
            ranked=ranked,
            pruned=pruned_candidates,
            simulations_run=sims_run,
            elapsed_ms=elapsed_ms,
        )
        return best, ranked, snapshot

    @staticmethod
    def _sample_particle(
        particles: List[BuyerParticle],
        cum_weights: List[float],
        rng: random.Random,
    ) -> BuyerParticle:
        target = rng.random() * cum_weights[-1]
        for p, cw in zip(particles, cum_weights):
            if target <= cw:
                return p
        return particles[-1]

    def _select_puct_child(self, root: TwinNode) -> TwinNode:
        # Guarantee each candidate receives at least 2 baseline visits before PUCT dominates
        for child in root.children:
            if child.visit_count < 2:
                return child

        best_score = -1e18
        best_child = root.children[0]
        sqrt_n = math.sqrt(root.visit_count + 1)
        for child in root.children:
            q = child.avg_reward
            u = self.exploration_c * child.prior_prob * sqrt_n / (1 + child.visit_count)
            score = q + u
            if score > best_score:
                best_score = score
                best_child = child
        return best_child

    def _simulate_rollout(
        self,
        cand: CandidateAction,
        particle: BuyerParticle,
        round_num: int,
        max_rounds: int,
        total_list: int,
        total_floor: int,
        fin: Dict[str, int],
        rng: random.Random,
    ) -> Tuple[float, bool, bool, str, int]:
        """Simulate buyer response + future continuation rounds under sampled latent buyer."""
        if cand.strategy == "accept":
            return cand.value_if_accepted, True, False, "Immediate Deal Accepted", 0

        if cand.strategy == "walk_away":
            return 0.0, False, False, "Seller Walked Away (No Deadlock)", 0

        # Sample continuous perturbation around particle's reservation for realistic uncertainty
        noise = rng.gauss(0.0, 0.015 if particle.archetype != "unpredictable" else 0.035)
        res_ratio = max(0.35, min(1.0, particle.reservation + noise))

        offer_ratio = cand.total_price / total_list
        r = round_num
        curr_offer_ratio = offer_ratio

        for step in range(max_rounds - round_num + 1):
            curr_r = round_num + step
            # Buyer tolerance at round curr_r
            x = min(1.0, curr_r / particle.deadline) ** particle.exponent
            buyer_tol = particle.anchor + (res_ratio - particle.anchor) * x

            if curr_offer_ratio <= buyer_tol + 0.002:
                deal_price = max(total_floor, int(round(curr_offer_ratio * total_list)))
                val = self.marginpilot.value_ratio(deal_price, fin)
                label = (
                    "Buyer Accepts Counter"
                    if step == 0
                    else f"Predicted Deal in Round {curr_r}"
                )
                return val, True, False, label, step

            # Did buyer walk away due to deadline?
            if curr_r >= particle.deadline and not particle.stubborn:
                return 0.0, False, False, f"Predicted Buyer Walk-Away (R{curr_r})", step

            # Reached end of round max_rounds without deal -> Deadlock!
            if curr_r >= max_rounds:
                return -self.marginpilot.deadlock_penalty, False, True, "Predicted Round-10 Deadlock Risk", step

            # Subsequent rollout seller concession policy: pace smoothly toward floor by deadline/round 9
            next_r = curr_r + 1
            floor_ratio = total_floor / total_list
            if next_r >= max_rounds:
                if res_ratio < floor_ratio - 0.005:
                    return 0.0, False, False, "Predicted Smart Walk-Away (R10)", step + 1
                curr_offer_ratio = floor_ratio
            else:
                target_close_r = min(max_rounds - 1, particle.deadline) if not particle.stubborn else (max_rounds - 1)
                steps_left = max(1, target_close_r - curr_r)
                curr_offer_ratio = max(
                    floor_ratio,
                    curr_offer_ratio - (curr_offer_ratio - floor_ratio) / steps_left,
                )

        return 0.0, False, False, "End of Horizon", max_rounds - round_num

    @staticmethod
    def _record_buyer_outcome_child(
        parent_node: TwinNode,
        outcome_label: str,
        round_num: int,
        reward: float,
        is_deal: bool,
        is_deadlock: bool,
    ) -> None:
        for child in parent_node.children:
            if child.label == outcome_label:
                child.visit_count += 1
                child.total_reward += reward
                child.total_sq_reward += reward * reward
                if is_deal:
                    child.accept_count += 1
                if is_deadlock:
                    child.deadlock_count += 1
                return
        if len(parent_node.children) < 5:
            node = TwinNode(
                node_id=f"{parent_node.node_id}_out_{len(parent_node.children)}",
                node_type="terminal" if (is_deal or is_deadlock or "Walk" in outcome_label) else "buyer_response",
                label=outcome_label,
                round_num=min(10, round_num + 1),
                visit_count=1,
                total_reward=reward,
                total_sq_reward=reward * reward,
                accept_count=1 if is_deal else 0,
                deadlock_count=1 if is_deadlock else 0,
            )
            parent_node.children.append(node)

    @staticmethod
    def _build_snapshot(
        negotiation_id: str,
        round_num: int,
        observed_history: List[Dict[str, Any]],
        root: Optional[TwinNode],
        selected: CandidateAction,
        ranked: List[CandidateAction],
        pruned: List[CandidateAction],
        simulations_run: int,
        elapsed_ms: float,
    ) -> Dict[str, Any]:
        """Serialize Digital Twin search tree and trade-off metrics for API / React Flow UI."""
        nodes: List[Dict[str, Any]] = []
        edges: List[Dict[str, Any]] = []

        # Observed past turn nodes
        prev_obs_id: Optional[str] = None
        for idx, turn in enumerate(observed_history[-6:]):
            obs_id = f"obs_{idx}"
            speaker = turn.get("from", "buyer")
            mtype = turn.get("type", "message")
            items = turn.get("items") or []
            total = 0.0
            for i in items:
                if isinstance(i, dict) and "unit_price" in i:
                    q_val = i.get("qty", 1)
                    p_val = i.get("unit_price", 0)
                    if (
                        not isinstance(q_val, bool)
                        and isinstance(q_val, (int, float))
                        and not isinstance(p_val, bool)
                        and isinstance(p_val, (int, float))
                        and math.isfinite(float(q_val))
                        and math.isfinite(float(p_val))
                    ):
                        total += float(q_val) * float(p_val)
            int_total = int(round(total)) if math.isfinite(total) and 0 <= total <= 10_000_000 else 0
            label = f"R{turn.get('round', '?')} {speaker.title()}: {mtype}" + (f" (₹{int_total:,})" if int_total > 0 else "")
            nodes.append(
                {
                    "id": obs_id,
                    "kind": "observed",
                    "label": label,
                    "round": turn.get("round", idx + 1),
                    "total_price": int_total,
                    "selected": False,
                    "policy_valid": True,
                }
            )
            if prev_obs_id is not None:
                edges.append({"id": f"e_{prev_obs_id}_{obs_id}", "source": prev_obs_id, "target": obs_id, "kind": "observed"})
            prev_obs_id = obs_id

        root_id = "twin_root"
        nodes.append(
            {
                "id": root_id,
                "kind": "current_state",
                "label": f"Current State (Round {round_num})",
                "round": round_num,
                "visit_count": root.visit_count if root else 1,
                "selected": True,
                "policy_valid": True,
            }
        )
        if prev_obs_id is not None:
            edges.append({"id": f"e_{prev_obs_id}_{root_id}", "source": prev_obs_id, "target": root_id, "kind": "observed"})

        if root:
            for child in root.children:
                cand = child.action_ref
                nodes.append(
                    {
                        "id": child.node_id,
                        "kind": "selected_candidate" if child.selected else "simulated_candidate",
                        "label": child.label,
                        "round": child.round_num,
                        "total_price": child.price_total,
                        "visit_count": child.visit_count,
                        "accept_prob": round(child.accept_prob, 4),
                        "deadlock_prob": round(child.deadlock_prob, 4),
                        "expected_value": round(child.avg_reward, 4),
                        "expected_profit": round(cand.expected_profit, 2) if cand else 0.0,
                        "profit": cand.profit if cand else 0,
                        "margin_pct": round(cand.margin_pct, 2) if cand else 0.0,
                        "uncertainty": round(child.std_reward, 4),
                        "utility_score": round(cand.utility_score, 4) if cand else 0.0,
                        "selected": child.selected,
                        "policy_valid": True,
                        "explanation": cand.explanation if cand else "",
                    }
                )
                edges.append(
                    {
                        "id": f"e_{root_id}_{child.node_id}",
                        "source": root_id,
                        "target": child.node_id,
                        "kind": "selected" if child.selected else "simulated",
                        "label": f"n={child.visit_count} | p={child.accept_prob:.0%}",
                    }
                )
                for sub in sorted(child.children, key=lambda x: x.visit_count, reverse=True)[:3]:
                    nodes.append(
                        {
                            "id": sub.node_id,
                            "kind": "predicted_outcome",
                            "label": sub.label,
                            "round": sub.round_num,
                            "visit_count": sub.visit_count,
                            "accept_prob": round(sub.accept_prob, 4),
                            "deadlock_prob": round(sub.deadlock_prob, 4),
                            "expected_value": round(sub.avg_reward, 4),
                            "selected": child.selected and sub.visit_count == max(c.visit_count for c in child.children),
                            "policy_valid": True,
                        }
                    )
                    edges.append(
                        {
                            "id": f"e_{child.node_id}_{sub.node_id}",
                            "source": child.node_id,
                            "target": sub.node_id,
                            "kind": "simulated",
                            "label": f"{sub.visit_count}/{max(1, child.visit_count)}",
                        }
                    )

        # Include pruned invalid candidates clearly tagged for auditability
        for idx, p_cand in enumerate(pruned[:3]):
            pid = f"pruned_{idx}_{p_cand.action_id}"
            nodes.append(
                {
                    "id": pid,
                    "kind": "pruned_invalid",
                    "label": p_cand.label,
                    "round": round_num,
                    "total_price": p_cand.total_price,
                    "visit_count": 0,
                    "accept_prob": 0.0,
                    "expected_value": 0.0,
                    "selected": False,
                    "policy_valid": False,
                    "pruned_reason": p_cand.pruned_reason,
                    "explanation": p_cand.explanation,
                }
            )
            edges.append(
                {
                    "id": f"e_{root_id}_{pid}",
                    "source": root_id,
                    "target": pid,
                    "kind": "pruned",
                    "label": "RuleSeal Blocked",
                }
            )

        return {
            "negotiation_id": negotiation_id,
            "round": round_num,
            "disclaimer": "Simulated futures are probabilistic estimates under MotiveMap beliefs, not guaranteed outcomes.",
            "simulations_run": simulations_run,
            "decision_latency_ms": round(elapsed_ms, 2),
            "selected_action_id": selected.action_id,
            "selected_strategy": selected.strategy,
            "nodes": nodes,
            "edges": edges,
            "tradeoff_curve": [
                {
                    "action_id": c.action_id,
                    "label": c.label,
                    "total_price": c.total_price,
                    "profit": c.profit,
                    "accept_prob": round(c.accept_prob, 4),
                    "expected_profit": round(c.expected_profit, 2),
                    "utility_score": round(c.utility_score, 4),
                    "selected": c.action_id == selected.action_id,
                }
                for c in ranked
            ],
        }
