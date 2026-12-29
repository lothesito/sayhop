// What the hands ask macOS for. Coordinates are points from the top left corner of the main display.
#pragma once
#include <stdbool.h>
#include <stdint.h>

int  sh_focused(void);                                   // CGWindowID of the focused window, -1 if there is none
bool sh_pointer(double *x, double *y);                   // where it is now
void sh_move(double x, double y);
void sh_button(double x, double y, bool right, int down, int count); // count is 2 on the second click
void sh_drag(double x, double y);                        // moves with the left button down
void sh_scroll(int lines);                               // positive = down
void sh_key(uint16_t code, uint64_t flags, int down);
void sh_text(const uint16_t *units, int n);              // up to 20 UTF-16 units
bool sh_secure_input(void);                              // a password field has the keyboard
int  sh_code_for(uint16_t character);                    // virtual key of a character in the current layout, -1 if none. First thread only
int  sh_watch(void);                                     // blocks and calls goKey; returns only if macOS refuses
int  sh_record(const char *device);                      // blocks and writes the microphone to stdout
void sh_permissions(bool ask, bool *accessibility, bool *screen, bool *input, int *microphone); // microphone: 0 not asked yet, 1 yes, 2 no
