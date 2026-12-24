"""U-Nets of two sizes and the input they read."""
import torch
from torch import nn

TEACHER, STUDENT = (32, 64, 128, 256), (8, 16, 32, 64)


def inputs(codes, base):
    """Radar codes (0 = no data) as brightness above the river's own level in that pass, plus a data / no-data channel.

    Using the river as zero removes most of the difference between Sentinel-1A and 1D, and between calm and windy days.
    """
    c = torch.as_tensor(codes).float(); b = torch.as_tensor(base).float().reshape(-1, 1, 1); ok = c > 0
    return torch.stack([torch.where(ok, ((c - b) / 8 / 5).clamp(-2, 4), 0.), ok.float()], 1)


def block(a, b):
    return nn.Sequential(nn.Conv2d(a, b, 3, padding=1, bias=False), nn.BatchNorm2d(b), nn.ReLU(True),
                         nn.Conv2d(b, b, 3, padding=1, bias=False), nn.BatchNorm2d(b), nn.ReLU(True))


class UNet(nn.Module):
    """Give it sides that divide by 8. Returns one logit per pixel; above 0 means water."""
    def __init__(self, widths):
        super().__init__(); w = list(widths)
        self.down = nn.ModuleList(block(a, b) for a, b in zip([2] + w[:-1], w)); self.pool = nn.MaxPool2d(2)
        self.up = nn.ModuleList(nn.ConvTranspose2d(w[i], w[i - 1], 2, 2) for i in range(len(w) - 1, 0, -1))
        self.join = nn.ModuleList(block(2 * w[i - 1], w[i - 1]) for i in range(len(w) - 1, 0, -1)); self.out = nn.Conv2d(w[0], 1, 1)

    def forward(self, x):
        keep = []
        for i, f in enumerate(self.down):
            x = f(x if i == 0 else self.pool(x)); keep.append(x)
        for up, join, side in zip(self.up, self.join, keep[-2::-1]): x = join(torch.cat([up(x), side], 1))
        return self.out(x)[:, 0]


def size(model): return sum(p.numel() for p in model.parameters())
