"""General dynamics laws for scoped force/acceleration quantities."""

from __future__ import annotations

from prototype_v2.subject_modules.physics.domain.quantities import (
    body_constant,
    gravity,
    segment,
)
from prototype_v2.subject_modules.physics.domain.rule_models import RuleVariant


def _safe_div(numerator: float, denominator: float) -> float:
    """Division helper with a small zero guard for deterministic rules."""

    if abs(denominator) < 1e-12:
        raise ValueError("division by zero")
    return numerator / denominator


def newton_axis_laws(
    phases: tuple[str, ...],
    body: int = 1,
) -> tuple[RuleVariant, ...]:
    """Generate Newton x/y laws for all ordered phase pairs."""

    mass = body_constant("m", body)
    rules: list[RuleVariant] = []

    for start_index in range(len(phases) - 1):
        for end_index in range(start_index + 1, len(phases)):
            start_phase = phases[start_index]
            end_phase = phases[end_index]

            ax = segment("ax", start_phase, end_phase, body)
            ay = segment("ay", start_phase, end_phase, body)
            fnx = segment("fnx", start_phase, end_phase, body)
            fny = segment("fny", start_phase, end_phase, body)

            rules.extend(
                (
                    RuleVariant(
                        id=f"newton_x_solve_fn_{start_phase}_{end_phase}",
                        family="dynamics.newton_x",
                        needs=(mass, ax),
                        input_names=("m", "ax"),
                        produces=fnx,
                        formula_text=f"{fnx.render()} = {mass.render()}*{ax.render()}",
                        compute_fn=lambda *, m, ax: m * ax,
                    ),
                    RuleVariant(
                        id=f"newton_x_solve_a_{start_phase}_{end_phase}",
                        family="dynamics.newton_x",
                        needs=(fnx, mass),
                        input_names=("fnx", "m"),
                        produces=ax,
                        formula_text=f"{ax.render()} = {fnx.render()} / {mass.render()}",
                        compute_fn=lambda *, fnx, m: fnx / m,
                    ),
                    RuleVariant(
                        id=f"newton_y_solve_fn_{start_phase}_{end_phase}",
                        family="dynamics.newton_y",
                        needs=(mass, ay),
                        input_names=("m", "ay"),
                        produces=fny,
                        formula_text=f"{fny.render()} = {mass.render()}*{ay.render()}",
                        compute_fn=lambda *, m, ay: m * ay,
                    ),
                    RuleVariant(
                        id=f"newton_y_solve_a_{start_phase}_{end_phase}",
                        family="dynamics.newton_y",
                        needs=(fny, mass),
                        input_names=("fny", "m"),
                        produces=ay,
                        formula_text=f"{ay.render()} = {fny.render()} / {mass.render()}",
                        compute_fn=lambda *, fny, m: fny / m,
                    ),
                )
            )

    return tuple(rules)


def weight_y_laws(
    phases: tuple[str, ...],
    body: int = 1,
) -> tuple[RuleVariant, ...]:
    """Generate y-weight laws for all ordered phase pairs."""

    mass = body_constant("m", body)
    grav = gravity()
    rules: list[RuleVariant] = []

    for start_index in range(len(phases) - 1):
        for end_index in range(start_index + 1, len(phases)):
            start_phase = phases[start_index]
            end_phase = phases[end_index]

            wy = segment("wy", start_phase, end_phase, body)

            rules.append(
                RuleVariant(
                    id=f"weight_y_solve_w_{start_phase}_{end_phase}",
                    family="dynamics.weight_y",
                    needs=(mass, grav),
                    input_names=("m", "g"),
                    produces=wy,
                    formula_text=f"{wy.render()} = -{mass.render()}*{grav.render()}",
                    compute_fn=lambda *, m, g: -m * g,
                )
            )

    return tuple(rules)


def weight_magnitude_laws(
    phases: tuple[str, ...],
    body: int = 1,
) -> tuple[RuleVariant, ...]:
    """Generate scalar weight-magnitude laws for all ordered phase pairs."""

    mass = body_constant("m", body)
    grav = gravity()
    rules: list[RuleVariant] = []

    for start_index in range(len(phases) - 1):
        for end_index in range(start_index + 1, len(phases)):
            start_phase = phases[start_index]
            end_phase = phases[end_index]

            w = segment("w", start_phase, end_phase, body)

            rules.extend(
                (
                    RuleVariant(
                        id=f"weight_mag_solve_w_{start_phase}_{end_phase}",
                        family="dynamics.weight_magnitude",
                        needs=(mass, grav),
                        input_names=("m", "g"),
                        produces=w,
                        formula_text=f"{w.render()} = {mass.render()}*{grav.render()}",
                        compute_fn=lambda *, m, g: m * g,
                    ),
                    RuleVariant(
                        id=f"weight_mag_solve_m_{start_phase}_{end_phase}",
                        family="dynamics.weight_magnitude",
                        needs=(w, grav),
                        input_names=("w", "g"),
                        produces=mass,
                        formula_text=f"{mass.render()} = {w.render()} / {grav.render()}",
                        compute_fn=lambda *, w, g: _safe_div(w, g),
                    ),
                    RuleVariant(
                        id=f"weight_mag_solve_g_{start_phase}_{end_phase}",
                        family="dynamics.weight_magnitude",
                        needs=(w, mass),
                        input_names=("w", "m"),
                        produces=grav,
                        formula_text=f"{grav.render()} = {w.render()} / {mass.render()}",
                        compute_fn=lambda *, w, m: _safe_div(w, m),
                    ),
                )
            )

    return tuple(rules)


def friction_scalar_laws(
    phases: tuple[str, ...],
    body: int = 1,
) -> tuple[RuleVariant, ...]:
    """Generate scalar friction laws for all ordered phase pairs."""

    mu = body_constant("mu", body)
    rules: list[RuleVariant] = []

    for start_index in range(len(phases) - 1):
        for end_index in range(start_index + 1, len(phases)):
            start_phase = phases[start_index]
            end_phase = phases[end_index]

            n = segment("n", start_phase, end_phase, body)
            f = segment("f", start_phase, end_phase, body)

            rules.extend(
                (
                    RuleVariant(
                        id=f"friction_solve_f_{start_phase}_{end_phase}",
                        family="dynamics.friction",
                        needs=(mu, n),
                        input_names=("mu", "n"),
                        produces=f,
                        formula_text=f"{f.render()} = {mu.render()}*{n.render()}",
                        compute_fn=lambda *, mu, n: mu * n,
                    ),
                    RuleVariant(
                        id=f"friction_solve_mu_{start_phase}_{end_phase}",
                        family="dynamics.friction",
                        needs=(f, n),
                        input_names=("f", "n"),
                        produces=mu,
                        formula_text=f"{mu.render()} = {f.render()} / {n.render()}",
                        compute_fn=lambda *, f, n: _safe_div(f, n),
                    ),
                    RuleVariant(
                        id=f"friction_solve_n_{start_phase}_{end_phase}",
                        family="dynamics.friction",
                        needs=(f, mu),
                        input_names=("f", "mu"),
                        produces=n,
                        formula_text=f"{n.render()} = {f.render()} / {mu.render()}",
                        compute_fn=lambda *, f, mu: _safe_div(f, mu),
                    ),
                )
            )

    return tuple(rules)
