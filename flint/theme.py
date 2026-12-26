"""Chart colours and typography. The page's own colours are at the top of styles.py."""

FONT = "'Urbanist', system-ui, -apple-system, 'Segoe UI', sans-serif"

INK = "#F8F0E9"
MUTED = "#A9B7D0"
LINE = "#1D3157"
CARD = "#0C1C3A"
MIST = "#526589"

# Categorical colours, in an order that stays readable for colour-blind people on CARD. Don't reorder or cycle them.
SERIES = ["#3478F6", "#EB5699", "#D28E05", "#9887EF", "#0AAC23", "#7C5CE8", "#00A888", "#E76624"]
MAIN = SERIES[0]
STEPS = ["#A8C9F3", "#7FAEF5", "#5893F6", "#3478F6"]  # One hue, light to dark, for funnel steps.
SCALE = [[0, "#142A52"], [1, "#A8C9F3"]]  # Low to high, for heatmaps.
