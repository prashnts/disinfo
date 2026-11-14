'''dipanel: discore on small standalone panels.

A panel is a view (state, t) -> pixels, a source of state and a sink, run by loop.run:
redraws at `fps` while something moves, sleeps otherwise. Pixels are float RGB (h, w, 3) in 0..1.

    unicorn     Pimoroni Unicorn HAT HD (16x16, SPI)
    preview     upscaled PNGs and film strips, for tests and docs
    moonraker   Klipper status over Moonraker's websocket (disinfo's client without xbus)
    limn        the limn plotter's 16x16 UI
'''
