"""Chart colours and typography, in dark and light. The page's own colours are at the top of styles.py.

Charts are drawn in the dark colours. charts.themed() swaps them for the light ones when a chart is shown, so
charts already in a conversation change too. Each colour used in a chart therefore needs its own entry in LIGHT.
"""

FONT = "'Urbanist', system-ui, -apple-system, 'Segoe UI', sans-serif"

INK = "#F8F0E9"
MUTED = "#A9B7D0"
LINE = "#1D3157"
CARD = "#0C1C3A"
MIST = "#526589"
TIP = "#142A52"

# Categorical colours, in an order that stays readable for colour-blind people on CARD. Don't reorder or cycle them.
SERIES = ["#3478F6", "#EB5699", "#D28E05", "#9887EF", "#0AAC23", "#7C5CE8", "#00A888", "#E76624"]
MAIN = SERIES[0]
SCALE = [[0, "#152B53"], [1, "#A9CAF4"]]  # Low to high, for heatmaps.

LIGHT = {
    INK: "#0B1B38", MUTED: "#51607C", LINE: "#E3E8F1", CARD: "#FFFFFF", MIST: "#A3B0C6", TIP: "#F1F5FD",
    **dict(zip(SERIES, ["#2463DB", "#D93A83", "#B07400", "#7F6BE0", "#0A8F1F", "#6A45D6", "#008F76", "#CF5514"])),
    SCALE[0][1]: "#E9F0FD", SCALE[1][1]: "#2464DC",
}
