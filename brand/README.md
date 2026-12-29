# The Sayhop brand

![The whole brand on one board](board.png)

## Files

| File | Use it for |
|---|---|
| `logo.svg`, `logo-on-dark.svg` | The name with its pointer, on light and dark grounds. The letters are shapes, so no font is needed |
| `pointer.svg` | The pointer alone |
| `icon.svg` | The icon of the program |
| `cover.png` | The picture of a shared link, 1280 × 640 |
| `board.png` | All of the above on one page |
| `windows.png` | The three shapes of the window, for the README. They are pictures of the real one |
| `fonts/` | Funnel Display and Mona Sans, under the SIL Open Font License. `SayhopSans.ttf` and `SayhopTitle.ttf` are the one weight of each that the screens load |

## Rules

**Name.** Sayhop, with one capital. The line under it is "Say it, and it hops to it."

**Pointer.** It always points up and to the left, as a real pointer does. Leave half a pointer free around it. Never turn it, stretch it or give it another colour. On a ground where the sunset does not show, use it all white or all night.

**Letter.** Funnel Display Bold for the name and the titles, with −2 % spacing. Mona Sans for the rest: weight 550 on the piece, 400 to read.

**Colour.** The pointer is the only thing with the sunset, besides its glow and the covers.

| Name | Value | Use |
|---|---|---|
| Sunset | `#FFB37A` → `#FF7D9B` → `#A98BFF` | The pointer, from its tip to its tail |
| Night | `#17171B` | The piece and the icon |
| Graphite | `#3A3A42` | Buttons |
| White | `#F7F7F8` | Text on night |
| Paper | `#F7F3EE` | Light grounds of pages |
| Mint | `#7EE2A8` | It is done |
| Amber | `#FFD27A` | It asks |

**Movement.** The piece drops softly from the top edge and goes back up. It never bounces.

**Voice.** Few words. It says what it did, and no more: «Listo», «Me detuve», «Abrí Firefox».

## Change it

The colours live in `ui/theme.blood`, where the program reads them. After a change there or in `pointer.svg`, run `python3 brand/build.py`. It cuts the letter of the piece, draws the logos, the cover and the board again, and needs fontTools, Pillow with Raqm and Chromium. `icon.svg` and the pointer in `ui/pointer.blood` are drawn by hand: change them too.
