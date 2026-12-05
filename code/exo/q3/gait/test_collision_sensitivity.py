"""Independent numerical checks for the constructed collision model."""

import itertools
import math
import unittest

from collision_sensitivity import collision_case, pulse_overlap


def numerical_overlap(width, shift_pp, shape, samples=6000):
    """Integrate the shifted pulse directly over the time window."""
    offset = shift_pp / 100
    step = width / samples
    work = 0.
    for i in range(samples):
        t = (i + .5) * step - offset
        if 0 <= t <= width:
            height = 1 / width if shape == "rectangle" else 4 * min(t, width-t) / width**2
            work += height * step
    return work


def projected_loss(mass, speed, half_angle, work):
    """Compute kinetic-energy change by projecting a Cartesian velocity."""
    angle = math.radians(2 * half_angle)
    leading_axis = (-math.sin(angle), math.cos(angle))
    velocity = (speed, math.sqrt(2 * work / mass))
    normal_velocity = sum(v * n for v, n in zip(velocity, leading_axis))
    if normal_velocity >= 0:
        return 0.
    after = tuple(v - normal_velocity*n for v, n in zip(velocity, leading_axis))
    return .5 * mass * (sum(v*v for v in velocity) - sum(v*v for v in after))


class CollisionSensitivityTests(unittest.TestCase):
    def test_pulse_quadrature(self):
        for width, shift, shape in itertools.product(
            (.08, .10, .12), (-15, -7.5, -2.5, 0, 2.5, 7.5, 15), ("rectangle", "triangle")
        ):
            with self.subTest(width=width, shift=shift, shape=shape):
                self.assertAlmostEqual(pulse_overlap(width, shift, shape),
                                       numerical_overlap(width, shift, shape), delta=2e-4)

    def test_independent_cartesian_projection(self):
        for mass, speed, angle, transfer, shift, shape in itertools.product(
            (73.5, 99.5), (.8, 1.4), (10, 20), (0, .1, 1), (-7.5, 0, 7.5), ("rectangle", "triangle")
        ):
            with self.subTest(mass=mass, speed=speed, angle=angle, transfer=transfer, shift=shift, shape=shape):
                overlap, aligned, shifted = collision_case(mass, speed, angle, 20, transfer, .1, shift, shape)
                self.assertAlmostEqual(aligned, projected_loss(mass, speed, angle, 20*transfer), places=10)
                self.assertAlmostEqual(shifted, projected_loss(mass, speed, angle, 20*transfer*overlap), places=10)

    def test_controls_and_monotonicity(self):
        for shape in ("rectangle", "triangle"):
            previous = 0.
            for shift in (0, 2.5, 5, 7.5, 10, 15):
                overlap, aligned, shifted = collision_case(80, 1, 15, 10, .1, .1, shift, shape)
                extra = shifted-aligned
                self.assertGreaterEqual(extra+1e-12, previous)
                self.assertAlmostEqual(overlap, pulse_overlap(.1, -shift, shape))
                if shift == 0:
                    self.assertAlmostEqual(extra, 0.)
                if shift >= 10:
                    self.assertEqual(overlap, 0.)
                previous = extra
                for work, transfer in ((0, .1), (10, 0)):
                    _, aligned, shifted = collision_case(80, 1, 15, work, transfer, .1, shift, shape)
                    self.assertAlmostEqual(aligned, shifted)

    def test_triangle_retains_center_work_better_at_small_shift(self):
        self.assertGreater(pulse_overlap(.1, 2.5, "triangle"), pulse_overlap(.1, 2.5, "rectangle"))
        self.assertLess(pulse_overlap(.1, 7.5, "triangle"), pulse_overlap(.1, 7.5, "rectangle"))

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):
            pulse_overlap(0, 5, "triangle")
        with self.assertRaises(ValueError):
            pulse_overlap(.1, 5, "unknown")
        with self.assertRaises(ValueError):
            collision_case(-1, 1, 15, 10, .1, .1, 0)


if __name__ == "__main__":
    unittest.main()
