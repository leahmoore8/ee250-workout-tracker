"""Shared gyro correction. AI-assisted development: OpenAI Codex.
Bias values must come from a stationary real recording, not synthetic tuning.
"""
from dataclasses import dataclass
import math

AXES = ('gx_dps', 'gy_dps', 'gz_dps')


@dataclass(frozen=True)
class ProcessingConfig:
    axis: str = 'gy_dps'
    sign: int = 1
    bias: tuple = (0.0, 0.0, 0.0)

    def __post_init__(self):
        if self.axis not in AXES or self.sign not in (-1, 1):
            raise ValueError('Choose a gyro axis and sign +1 or -1')
        if len(self.bias) != 3 or not all(math.isfinite(v) for v in self.bias):
            raise ValueError('Gyro bias must contain three finite values in deg/s')

    def correct(self, gx, gy, gz):
        return tuple(value-bias for value, bias in zip((gx, gy, gz), self.bias))

    def select(self, corrected):
        return self.sign * corrected[AXES.index(self.axis)]

    @property
    def label(self):
        return f'{self.axis}, sign {self.sign:+d}, bias {self.bias} deg/s'


def add_arguments(parser):
    parser.add_argument('--axis', choices=AXES, default='gy_dps')
    parser.add_argument('--sign', type=int, choices=(-1, 1), default=1)
    parser.add_argument('--gyro-bias', nargs=3, type=float, default=(0, 0, 0),
                        metavar=('GX', 'GY', 'GZ'), help='Stationary gyro offsets in deg/s; subtracted before processing')


def from_args(args):
    return ProcessingConfig(args.axis, args.sign, tuple(args.gyro_bias))
