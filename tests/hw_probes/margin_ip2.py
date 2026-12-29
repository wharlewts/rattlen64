"""Offline warm SP margin experiment, registered only inside this CLI."""
import check_margin
from resident_ip2 import Panel, campaign, cli, original, physical, summary

PANEL = Panel("margin", 2780, (17, 20), (16, 17), check_margin)
GROUP = PANEL.group
EXPECTED = PANEL.expected
registered = PANEL.registered
trial = PANEL.trial
prediction = PANEL.prediction
cycle = PANEL.cycle
score = PANEL.score


def main():
    cli(PANEL, __doc__)


if __name__ == "__main__":
    main()
