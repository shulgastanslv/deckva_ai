"""Edit markers in seconds. The first downbeat follows a short pickup."""
BPM = 120
QUARTER = 60 / BPM
SECONDS = 30
PICKUP = .1
PROMPT = "Threads: First 5K in 2026. What if I walk half?"
TAPS = tuple(1.81 + i*.029 + (.11 if i > PROMPT.index(".") else 0)
             for i in range(len(PROMPT)))
SEND = 3.90
RENAME = 13.15
CUTS = (4.1, 5.85, 7.1, 8.6, 9.6, 11.1, 12.1, 13.6, 15.1, 16.1,
        17.6, 18.6, 19.6, 20.6, 21.6, 22.6, 23.6, 24.6, 25.1, 27.1, 28.1)
