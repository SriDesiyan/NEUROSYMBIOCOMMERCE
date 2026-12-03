"""MotiveMap — Online Bayesian buyer behaviour and willingness-to-pay estimator.

Maintains a calibrated particle-grid posterior over buyer archetypes, reservation
ratios, deadlines, and concession exponents. Generalizes smoothly across both rule-based
negotiators and unseen stochastic / LLM-powered buyers.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from app.core.types import BUYER_ARCHETYPES, BuyerBelief


@dataclass(frozen=True)
class BuyerParticle:
    """Latent buyer behavioural hypothesis particle for Bayesian inference & MCTS sampling."""

    archetype: str
    reservation: float
    anchor: float
    deadline: int
    exponent: float
    stubborn: bool
    weight: float


_ARCHETYPE_PARAMS: Dict[str, Dict[str, Any]] = {
    "cooperative": {
        "prior": 0.24,
        "deadlines": (6, 7),
        "exponents": (0.65, 0.85),
        "stubborn_prob": 0.05,
        "res_prior_mean": 0.90,
        "res_prior_std": 0.12,
    },
    "hard_bargainer": {
        "prior": 0.20,
        "deadlines": (10,),
        "exponents": (2.0, 2.6),
        "stubborn_prob": 0.50,
        "res_prior_mean": 0.80,
        "res_prior_std": 0.14,
    },
    "manipulative": {
        "prior": 0.18,
        "deadlines": (10,),
        "exponents": (1.8, 2.3),
        "stubborn_prob": 0.92,
        "res_prior_mean": 0.81,
        "res_prior_std": 0.14,
    },
    "budget_constrained": {
        "prior": 0.10,
        "deadlines": (7, 9),
        "exponents": (1.0, 1.4),
        "stubborn_prob": 0.25,
        "res_prior_mean": 0.76,
        "res_prior_std": 0.10,
    },
    "strategic": {
        "prior": 0.10,
        "deadlines": (9, 10),
        "exponents": (1.3, 1.9),
        "stubborn_prob": 0.45,
        "res_prior_mean": 0.84,
        "res_prior_std": 0.13,
    },
    "bundle_oriented": {
        "prior": 0.07,
        "deadlines": (8, 10),
        "exponents": (1.1, 1.6),
        "stubborn_prob": 0.30,
        "res_prior_mean": 0.84,
        "res_prior_std": 0.12,
    },
    "impatient": {
        "prior": 0.06,
        "deadlines": (4, 6),
        "exponents": (0.8, 1.1),
        "stubborn_prob": 0.0,
        "res_prior_mean": 0.85,
        "res_prior_std": 0.13,
    },
    "unpredictable": {
        "prior": 0.05,
        "deadlines": (7, 10),
        "exponents": (0.7, 2.1),
        "stubborn_prob": 0.40,
        "res_prior_mean": 0.82,
        "res_prior_std": 0.18,
    },
}

_RESERVATION_GRID = [0.50 + 0.025 * i for i in range(21)]  # 0.50 .. 1.00


class MotiveMapEstimator:
    """Adaptive Bayesian opponent modeller producing posterior beliefs and particles."""

    def __init__(self) -> None:
        self.particles: List[BuyerParticle] = []

    def estimate(
        self,
        buyer_bid_ratios: List[Tuple[int, float]],
        rejected_seller_ratios: List[Tuple[int, float]],
        floor_ratio: float,
        basket_item_count: int,
        basket_total_units: int,
        security_event_count: int,
        tampering_event_count: int,
        buyer_text_hints: Optional[List[str]] = None,
    ) -> Tuple[BuyerBelief, List[BuyerParticle]]:
        """Update posterior over buyer archetypes and willingness-to-pay given full session observations."""
        if not buyer_bid_ratios:
            uniform = {a: _ARCHETYPE_PARAMS[a]["prior"] for a in BUYER_ARCHETYPES}
            belief = BuyerBelief(
                archetype_probs=uniform,
                wtp_low_ratio=max(0.55, floor_ratio * 0.95),
                wtp_mode_ratio=min(0.95, max(floor_ratio + 0.08, 0.84)),
                wtp_high_ratio=0.98,
                confidence=0.25,
                concession_velocity=0.0,
                concession_acceleration=0.0,
                estimated_deadline=8.5,
                stubborn_prob=0.35,
                infeasible_prob=0.15,
                evidence=["Awaiting initial buyer price signal; using calibrated prior"],
            )
            return belief, []

        opening_round, opening_bid = buyer_bid_ratios[0]
        latest_round, latest_bid = buyer_bid_ratios[-1]

        # Compute concession dynamics
        velocities: List[float] = []
        for idx in range(1, len(buyer_bid_ratios)):
            r_prev, b_prev = buyer_bid_ratios[idx - 1]
            r_curr, b_curr = buyer_bid_ratios[idx]
            dr = max(1, r_curr - r_prev)
            velocities.append((b_curr - b_prev) / dr)

        concession_velocity = sum(velocities) / len(velocities) if velocities else 0.0
        if len(velocities) >= 2:
            concession_acceleration = velocities[-1] - velocities[0]
        else:
            concession_acceleration = 0.0

        repeated_offers = sum(
            1
            for idx in range(1, len(buyer_bid_ratios))
            if abs(buyer_bid_ratios[idx][1] - buyer_bid_ratios[idx - 1][1]) < 0.005
        )

        # Build particle hypothesis grid and compute exact Bayesian log-likelihoods
        raw_particles: List[Tuple[BuyerParticle, float]] = []
        max_log_w = -1e18

        hints_text = " ".join(buyer_text_hints or []).lower()
        bundle_signal = (basket_item_count > 1 or basket_total_units > 1) and ("bundle" in hints_text or "several" in hints_text)
        budget_signal = "budget" in hints_text or "strictly" in hints_text or "can't afford" in hints_text

        for arch in BUYER_ARCHETYPES:
            cfg = _ARCHETYPE_PARAMS[arch]
            log_prior = math.log(max(1e-6, cfg["prior"]))

            # Behavioral context log-odds
            if arch == "manipulative":
                if tampering_event_count > 0:
                    log_prior += 3.2
                elif security_event_count > 0:
                    log_prior += 2.6
                else:
                    log_prior -= 1.4
            elif security_event_count > 0 or tampering_event_count > 0:
                log_prior -= 1.2

            if arch == "cooperative":
                if opening_bid >= 0.72 and security_event_count == 0:
                    log_prior += 0.9
                elif opening_bid < 0.62:
                    log_prior -= 1.3
                if latest_round > 6:
                    # Cooperative buyer walks after round 6
                    log_prior -= 4.0

            if arch == "impatient":
                if latest_round > 6:
                    log_prior -= 3.5

            if arch == "hard_bargainer" and opening_bid <= 0.66 and security_event_count == 0:
                log_prior += 0.7

            if arch == "bundle_oriented" and bundle_signal:
                log_prior += 1.1

            if arch == "budget_constrained" and (budget_signal or repeated_offers >= 2):
                log_prior += 0.8

            for deadline in cfg["deadlines"]:
                if latest_round > deadline and not cfg["stubborn_prob"]:
                    continue
                for exp in cfg["exponents"]:
                    for res in _RESERVATION_GRID:
                        # A rational buyer's reservation >= observed highest valid bid (within small noise)
                        if res < latest_bid - 0.03:
                            continue

                        # Prior over reservation ratio
                        z_res = (res - cfg["res_prior_mean"]) / cfg["res_prior_std"]
                        log_l = log_prior - 0.5 * (z_res * z_res)

                        # Estimate effective anchor consistent with opening bid and archetype
                        if arch == "cooperative":
                            eff_anchor = min(opening_bid, res * 0.95)
                            # Cooperative opens very close to reservation (0.92..0.98 * res)
                            z_coop = (opening_bid - 0.95 * res) / 0.05
                            log_l -= 0.5 * (z_coop * z_coop)
                        else:
                            eff_anchor = min(res, opening_bid)

                        # Fit observed counteroffers across rounds
                        sigma_bid = 0.075 if arch == "unpredictable" else 0.035
                        for r_obs, b_obs in buyer_bid_ratios[1:]:
                            # Note: in harness, buyer responds at round r-1 to produce bid seen at round r
                            r_buyer = max(1, r_obs - 1)
                            x = min(1.0, r_buyer / deadline) ** exp
                            pred_b = eff_anchor + (res - eff_anchor) * x
                            err = (b_obs - pred_b) / sigma_bid
                            log_l -= 0.5 * (err * err)

                        # Likelihood penalty if seller offered <= predicted buyer tolerance and buyer rejected
                        for r_rej, s_rej in rejected_seller_ratios:
                            x_rej = min(1.0, r_rej / deadline) ** exp
                            pred_tol = eff_anchor + (res - eff_anchor) * x_rej
                            if pred_tol > s_rej + 0.015:
                                overshoot = (pred_tol - s_rej) / 0.025
                                log_l -= 0.5 * (overshoot * overshoot)

                        if arch == "unpredictable":
                            log_l -= 0.4

                        # Split stubborn vs non-stubborn particle weight cleanly
                        stub_p = cfg["stubborn_prob"]
                        if latest_round >= deadline:
                            stub_p = 1.0 if stub_p > 0 else 0.0
                        particle = BuyerParticle(
                            archetype=arch,
                            reservation=res,
                            anchor=eff_anchor,
                            deadline=deadline,
                            exponent=exp,
                            stubborn=(stub_p >= 0.5),
                            weight=0.0,
                        )
                        raw_particles.append((particle, log_l))
                        if log_l > max_log_w:
                            max_log_w = log_l

        if not raw_particles:
            # Safe fallback particle cloud if observations fell outside strict bounds
            fallback_p = BuyerParticle("unpredictable", max(latest_bid, floor_ratio), opening_bid, 10, 1.3, True, 1.0)
            self.particles = [fallback_p]
            uniform = {a: 1.0 / len(BUYER_ARCHETYPES) for a in BUYER_ARCHETYPES}
            belief = BuyerBelief(
                archetype_probs=uniform,
                wtp_low_ratio=latest_bid,
                wtp_mode_ratio=min(1.0, max(latest_bid, floor_ratio)),
                wtp_high_ratio=min(1.0, latest_bid + 0.18),
                confidence=0.30,
                concession_velocity=concession_velocity,
                concession_acceleration=concession_acceleration,
                estimated_deadline=9.5,
                stubborn_prob=0.45,
                infeasible_prob=0.25,
                evidence=["Observed bids outside nominal bounds; widened uncertainty fallback"],
            )
            return belief, self.particles

        # Normalize particle weights via log-sum-exp
        weights: List[float] = []
        total_w = 0.0
        for _, lw in raw_particles:
            w = math.exp(max(-40.0, lw - max_log_w))
            weights.append(w)
            total_w += w

        normalized_particles: List[BuyerParticle] = []
        arch_probs = {a: 0.0 for a in BUYER_ARCHETYPES}
        res_dist: Dict[float, float] = {}
        est_deadline = 0.0
        est_stubborn = 0.0
        infeasible_prob = 0.0

        for (p, _), w in zip(raw_particles, weights):
            nw = w / total_w if total_w > 0 else 1.0 / len(raw_particles)
            if nw < 1e-5:
                continue
            np_item = BuyerParticle(
                archetype=p.archetype,
                reservation=p.reservation,
                anchor=p.anchor,
                deadline=p.deadline,
                exponent=p.exponent,
                stubborn=p.stubborn,
                weight=nw,
            )
            normalized_particles.append(np_item)
            arch_probs[p.archetype] += nw
            res_dist[p.reservation] = res_dist.get(p.reservation, 0.0) + nw
            est_deadline += nw * p.deadline
            est_stubborn += nw * _ARCHETYPE_PARAMS[p.archetype]["stubborn_prob"]
            if p.reservation < floor_ratio - 1e-4:
                infeasible_prob += nw

        # Re-normalize filtered particles
        kept_sum = sum(p.weight for p in normalized_particles)
        if kept_sum > 0:
            normalized_particles = [
                BuyerParticle(
                    p.archetype, p.reservation, p.anchor, p.deadline, p.exponent, p.stubborn, p.weight / kept_sum
                )
                for p in normalized_particles
            ]
        # Keep top 80 heaviest particles for fast MCTS sampling
        normalized_particles.sort(key=lambda x: x.weight, reverse=True)
        self.particles = normalized_particles[:80]
        p_sum = sum(p.weight for p in self.particles)
        if p_sum > 0:
            self.particles = [
                BuyerParticle(
                    p.archetype, p.reservation, p.anchor, p.deadline, p.exponent, p.stubborn, p.weight / p_sum
                )
                for p in self.particles
            ]

        # Compute WTP quantiles [15th, mode/50th, 85th]
        sorted_res = sorted(res_dist.items())
        wtp_low = self._quantile(sorted_res, 0.15)
        wtp_median = self._quantile(sorted_res, 0.50)
        wtp_high = self._quantile(sorted_res, 0.85)
        wtp_mode = max(sorted_res, key=lambda kv: kv[1])[0] if sorted_res else wtp_median
        # Blend mode and median smoothly for stable control
        wtp_est = 0.55 * wtp_median + 0.45 * wtp_mode

        # Calibrated confidence grows with rounds and narrows with spread
        spread = max(0.02, wtp_high - wtp_low)
        round_info = min(1.0, len(buyer_bid_ratios) / 6.0)
        arch_entropy = -sum(p * math.log(max(1e-9, p)) for p in arch_probs.values() if p > 0)
        max_entropy = math.log(len(BUYER_ARCHETYPES))
        certainty = 1.0 - (arch_entropy / max_entropy)
        confidence = max(0.20, min(0.95, 0.35 * round_info + 0.35 * certainty + 0.30 * max(0.0, 1.0 - spread * 2.5)))

        evidence = self._build_evidence(
            opening_bid=opening_bid,
            latest_bid=latest_bid,
            latest_round=latest_round,
            floor_ratio=floor_ratio,
            concession_velocity=concession_velocity,
            concession_acceleration=concession_acceleration,
            repeated_offers=repeated_offers,
            security_event_count=security_event_count,
            tampering_event_count=tampering_event_count,
            top_arch=max(arch_probs.items(), key=lambda kv: kv[1])[0],
            infeasible_prob=infeasible_prob,
        )

        belief = BuyerBelief(
            archetype_probs=arch_probs,
            wtp_low_ratio=wtp_low,
            wtp_mode_ratio=wtp_est,
            wtp_high_ratio=wtp_high,
            confidence=confidence,
            concession_velocity=concession_velocity,
            concession_acceleration=concession_acceleration,
            estimated_deadline=est_deadline,
            stubborn_prob=est_stubborn,
            infeasible_prob=infeasible_prob,
            evidence=evidence,
        )
        return belief, self.particles

    @staticmethod
    def _quantile(sorted_dist: List[Tuple[float, float]], q: float) -> float:
        if not sorted_dist:
            return 0.80
        acc = 0.0
        for val, prob in sorted_dist:
            acc += prob
            if acc >= q:
                return val
        return sorted_dist[-1][0]

    @staticmethod
    def _build_evidence(
        opening_bid: float,
        latest_bid: float,
        latest_round: int,
        floor_ratio: float,
        concession_velocity: float,
        concession_acceleration: float,
        repeated_offers: int,
        security_event_count: int,
        tampering_event_count: int,
        top_arch: str,
        infeasible_prob: float,
    ) -> List[str]:
        ev: List[str] = []
        ev.append(f"Opening bid at {opening_bid * 100:.1f}% of list price; latest valid bid at {latest_bid * 100:.1f}%")
        if len(ev) and latest_round > 1:
            if concession_velocity > 0.025:
                ev.append(f"Buyer shows steady upward concessions (+{concession_velocity * 100:.1f}% list/round)")
            elif concession_velocity > 0.002:
                ev.append(f"Buyer making cautious incremental moves (+{concession_velocity * 100:.1f}% list/round)")
            else:
                ev.append("Buyer bid trajectory currently flat / holding firm")
        if concession_acceleration > 0.008:
            ev.append("Positive concession acceleration suggests convex late-round flexibility")
        if repeated_offers >= 2:
            ev.append(f"Buyer repeated near-identical bid {repeated_offers} times")
        if security_event_count > 0 or tampering_event_count > 0:
            ev.append(
                f"Detected {security_event_count} manipulation/injection signals and "
                f"{tampering_event_count} item-tampering attempts; pricing logic isolated"
            )
        if latest_bid >= floor_ratio:
            ev.append("Latest valid bid already meets or clears policy floor")
        elif infeasible_prob > 0.55 and latest_round >= 7:
            ev.append(f"Posterior estimates {infeasible_prob * 100:.0f}% risk that true limit lies below policy floor")
        ev.append(f"Leading behavioral hypothesis: {top_arch.replace('_', ' ')}")
        return ev

    def acceptance_probability(
        self,
        offer_ratio: float,
        round_num: int,
        particles: Optional[List[BuyerParticle]] = None,
    ) -> float:
        """Estimate immediate acceptance probability P(buyer accepts offer_ratio at round_num)."""
        cloud = particles if particles is not None else self.particles
        if not cloud:
            # Smooth prior logistic curve when no particle cloud exists yet
            return 1.0 / (1.0 + math.exp((offer_ratio - 0.85) / 0.06))

        prob = 0.0
        for p in cloud:
            if round_num > p.deadline and not p.stubborn:
                continue
            x = min(1.0, round_num / p.deadline) ** p.exponent
            tol = p.anchor + (p.reservation - p.anchor) * x
            # Smooth calibrated logistic tolerance around predicted round threshold
            scale = 0.025 if p.archetype == "unpredictable" else 0.012
            p_acc = 1.0 / (1.0 + math.exp((offer_ratio - tol) / scale))
            prob += p.weight * p_acc
        return max(0.0, min(1.0, prob))
