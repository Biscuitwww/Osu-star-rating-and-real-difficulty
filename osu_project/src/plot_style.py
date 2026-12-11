"""Common matplotlib style for all figures."""
import matplotlib.pyplot as plt

BLUE = "#3b6ea5"
RED = "#c0392b"
GREY = "#b9c7d6"
ORANGE = "#d68910"


def setup():
    plt.rcParams.update({
        "figure.dpi": 150, "savefig.dpi": 200, "font.size": 8,
        "axes.titlesize": 9, "axes.spines.top": False, "axes.spines.right": False,
    })
