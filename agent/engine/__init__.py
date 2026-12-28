"""Works inside one window: reads it, decides what to touch, touches it and checks what changed.

It knows nothing about the voice, the piece on screen or the other windows: that is the product, in `sayhop/`.
The operating system is behind `platforms/`, and the models are behind `providers.py`.

    screen, tree, live, eyes, looks   what the window shows
    page                              all of it together, and how it changes
    choose, plan, risk                what to touch, how to go on in doubt, and what needs permission
    touch                             the only place that uses the mouse and the keyboard
    worker                            one order, from the phrase to its result
"""
