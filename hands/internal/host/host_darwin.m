#import <AVFoundation/AVFoundation.h>
#import <AppKit/AppKit.h>
#import <ApplicationServices/ApplicationServices.h>
#import <AudioToolbox/AudioToolbox.h>
#import <Carbon/Carbon.h>
#include <unistd.h>
#include "host_darwin.h"

// Not in the public headers, and the only way to know which window an accessibility element is.
extern AXError _AXUIElementGetWindow(AXUIElementRef element, CGWindowID *id);
extern void goKey(int code, int down);

static const int64_t OURS = 0x5341594850; // marks the events made here, so that they do not count as the person's

static CGEventSourceRef source(void) {
    static CGEventSourceRef s;
    static dispatch_once_t once;
    dispatch_once(&once, ^{
        s = CGEventSourceCreate(kCGEventSourceStatePrivate); // private: what the person holds down does not mix with our keys
        if (s) CGEventSourceSetUserData(s, OURS);
    });
    return s;
}

static void post(CGEventRef e, uint64_t flags) {
    if (!e) return;
    CGEventSetFlags(e, flags);
    CGEventPost(kCGHIDEventTap, e);
    CFRelease(e);
}

// --- focus

static int number(CFDictionaryRef d, CFStringRef key) {
    int v = 0;
    CFNumberRef n = CFDictionaryGetValue(d, key);
    if (n) CFNumberGetValue(n, kCFNumberIntType, &v);
    return v;
}

// The first normal window from front to back belongs to the active program, unless that program has none.
static bool front(pid_t *pid, int *window) {
    CFArrayRef all = CGWindowListCopyWindowInfo(kCGWindowListOptionOnScreenOnly | kCGWindowListExcludeDesktopElements, kCGNullWindowID);
    if (!all) return false;
    bool found = false;
    for (CFIndex i = 0; i < CFArrayGetCount(all) && !found; i++) {
        CFDictionaryRef w = CFArrayGetValueAtIndex(all, i);
        CGRect r = CGRectZero;
        CFDictionaryRef bounds = CFDictionaryGetValue(w, kCGWindowBounds);
        if (bounds) CGRectMakeWithDictionaryRepresentation(bounds, &r);
        if (number(w, kCGWindowLayer) != 0 || r.size.width < 40 || r.size.height < 40) continue;
        *pid = number(w, kCGWindowOwnerPID);
        *window = number(w, kCGWindowNumber);
        found = true;
    }
    CFRelease(all);
    return found;
}

int sh_focused(void) {
    @autoreleasepool {
        pid_t pid;
        int window;
        if (!front(&pid, &window)) return -1;
        AXUIElementRef app = AXUIElementCreateApplication(pid);
        AXUIElementSetMessagingTimeout(app, 0.3f);
        CFTypeRef v = NULL;
        if (AXUIElementCopyAttributeValue(app, kAXFrontmostAttribute, &v) == kAXErrorSuccess && v) {
            if (!CFBooleanGetValue(v)) window = -1;
            CFRelease(v);
        }
        v = NULL;
        if (window > 0 && AXUIElementCopyAttributeValue(app, kAXFocusedWindowAttribute, &v) == kAXErrorSuccess && v) {
            CGWindowID id = 0;
            if (_AXUIElementGetWindow(v, &id) == kAXErrorSuccess && id) window = (int)id;
            CFRelease(v);
        }
        CFRelease(app);
        return window;
    }
}

// --- mouse and keyboard

bool sh_pointer(double *x, double *y) {
    CGEventRef e = CGEventCreate(NULL);
    if (!e) return false;
    CGPoint p = CGEventGetLocation(e);
    CFRelease(e); *x = p.x; *y = p.y;
    return true;
}

void sh_move(double x, double y) { post(CGEventCreateMouseEvent(source(), kCGEventMouseMoved, CGPointMake(x, y), kCGMouseButtonLeft), 0); }

void sh_drag(double x, double y) { post(CGEventCreateMouseEvent(source(), kCGEventLeftMouseDragged, CGPointMake(x, y), kCGMouseButtonLeft), 0); }

void sh_button(double x, double y, bool right, int down, int count) {
    CGEventType what = right ? (down ? kCGEventRightMouseDown : kCGEventRightMouseUp) : (down ? kCGEventLeftMouseDown : kCGEventLeftMouseUp);
    CGEventRef e = CGEventCreateMouseEvent(source(), what, CGPointMake(x, y), right ? kCGMouseButtonRight : kCGMouseButtonLeft);
    if (e) CGEventSetIntegerValueField(e, kCGMouseEventClickState, count);
    post(e, 0);
}

void sh_scroll(int lines) { post(CGEventCreateScrollWheelEvent(source(), kCGScrollEventUnitLine, 1, -lines), 0); }

void sh_key(uint16_t code, uint64_t flags, int down) { post(CGEventCreateKeyboardEvent(source(), code, down), flags); }

void sh_text(const uint16_t *units, int n) {
    for (int down = 1; down >= 0; down--) {
        CGEventRef e = CGEventCreateKeyboardEvent(source(), 0, down);
        if (e) CGEventKeyboardSetUnicodeString(e, n, units);
        post(e, 0);
    }
}

bool sh_secure_input(void) { return IsSecureEventInputEnabled(); }

int sh_code_for(uint16_t character) {
    TISInputSourceRef input = TISCopyCurrentASCIICapableKeyboardLayoutInputSource();
    if (!input) return -1;
    int found = -1;
    CFDataRef data = TISGetInputSourceProperty(input, kTISPropertyUnicodeKeyLayoutData);
    for (UInt16 code = 0; data && code < 128 && found < 0; code++) {
        UInt32 dead = 0;
        UniChar out[4];
        UniCharCount n = 0;
        OSStatus s = UCKeyTranslate((const UCKeyboardLayout *)CFDataGetBytePtr(data), code, kUCKeyActionDown, 0, LMGetKbdType(), kUCKeyTranslateNoDeadKeysMask, &dead, 4, &n, out);
        if (s == noErr && n == 1 && out[0] == character) found = code;
    }
    CFRelease(input);
    return found;
}

// --- the person

static CFMachPortRef tap;

// Modifiers do not go down and up: they change the flags. These bits tell left from right.
static bool modifier_down(int code, CGEventFlags f) {
    switch (code) {
        case kVK_Control: return f & 0x1;
        case kVK_Shift: return f & 0x2;
        case kVK_RightShift: return f & 0x4;
        case kVK_Command: return f & 0x8;
        case kVK_RightCommand: return f & 0x10;
        case kVK_Option: return f & 0x20;
        case kVK_RightOption: return f & 0x40;
        case kVK_RightControl: return f & 0x2000;
        case kVK_Function: return f & kCGEventFlagMaskSecondaryFn;
        default: return f & kCGEventFlagMaskAlphaShift;
    }
}

static CGEventRef seen(CGEventTapProxy proxy, CGEventType type, CGEventRef e, void *info) {
    if (type == kCGEventTapDisabledByTimeout || type == kCGEventTapDisabledByUserInput) { CGEventTapEnable(tap, true); return e; }
    if (CGEventGetIntegerValueField(e, kCGEventSourceUserData) == OURS) return e;
    int code = (int)CGEventGetIntegerValueField(e, kCGKeyboardEventKeycode);
    switch (type) {
        case kCGEventKeyDown: if (!CGEventGetIntegerValueField(e, kCGKeyboardEventAutorepeat)) goKey(code, 1); break;
        case kCGEventKeyUp: goKey(code, 0); break;
        case kCGEventFlagsChanged: goKey(code, modifier_down(code, CGEventGetFlags(e))); break;
        default: goKey(-1, 1); // a mouse button
    }
    return e;
}

int sh_watch(void) {
    CGEventMask mask = CGEventMaskBit(kCGEventKeyDown) | CGEventMaskBit(kCGEventKeyUp) | CGEventMaskBit(kCGEventFlagsChanged) |
                       CGEventMaskBit(kCGEventLeftMouseDown) | CGEventMaskBit(kCGEventRightMouseDown) | CGEventMaskBit(kCGEventOtherMouseDown);
    tap = CGEventTapCreate(kCGSessionEventTap, kCGHeadInsertEventTap, kCGEventTapOptionListenOnly, mask, seen, NULL);
    if (!tap) return 1;
    CFRunLoopSourceRef s = CFMachPortCreateRunLoopSource(NULL, tap, 0);
    CFRunLoopAddSource(CFRunLoopGetCurrent(), s, kCFRunLoopCommonModes);
    CGEventTapEnable(tap, true);
    CFRunLoopRun();
    return 1;
}

// --- the microphone

static void recorded(void *info, AudioQueueRef q, AudioQueueBufferRef b, const AudioTimeStamp *t, UInt32 n, const AudioStreamPacketDescription *d) {
    const char *p = b->mAudioData;
    for (size_t left = b->mAudioDataByteSize; left > 0;) {
        ssize_t w = write(STDOUT_FILENO, p, left);
        if (w <= 0) _exit(0); // nobody listens any more
        p += w;
        left -= (size_t)w;
    }
    AudioQueueEnqueueBuffer(q, b, 0, NULL);
}

int sh_record(const char *device) {
    const UInt32 frames = 480; // 20 ms
    AudioStreamBasicDescription f = {
        .mSampleRate = 24000, .mFormatID = kAudioFormatLinearPCM, .mFormatFlags = kLinearPCMFormatFlagIsSignedInteger | kLinearPCMFormatFlagIsPacked,
        .mBytesPerPacket = 2, .mFramesPerPacket = 1, .mBytesPerFrame = 2, .mChannelsPerFrame = 1, .mBitsPerChannel = 16,
    };
    AudioQueueRef q;
    OSStatus e = AudioQueueNewInput(&f, recorded, NULL, NULL, NULL, 0, &q);
    if (e) return e;
    if (*device) {
        CFStringRef uid = CFStringCreateWithCString(NULL, device, kCFStringEncodingUTF8);
        e = AudioQueueSetProperty(q, kAudioQueueProperty_CurrentDevice, &uid, sizeof uid);
        CFRelease(uid);
        if (e) return e;
    }
    for (int i = 0; i < 4; i++) {
        AudioQueueBufferRef b;
        if ((e = AudioQueueAllocateBuffer(q, frames * 2, &b)) || (e = AudioQueueEnqueueBuffer(q, b, 0, NULL))) return e;
    }
    if ((e = AudioQueueStart(q, NULL))) return e;
    CFRunLoopRun();
    return 0;
}

// --- permissions

void sh_permissions(bool ask, bool *accessibility, bool *screen, bool *input, int *microphone) {
    @autoreleasepool {
        *accessibility = AXIsProcessTrustedWithOptions((__bridge CFDictionaryRef) @{ (__bridge id)kAXTrustedCheckOptionPrompt : @(ask) });
        *screen = CGPreflightScreenCaptureAccess() || (ask && CGRequestScreenCaptureAccess());
        *input = CGPreflightListenEventAccess() || (ask && CGRequestListenEventAccess());
        if (ask && [AVCaptureDevice authorizationStatusForMediaType:AVMediaTypeAudio] == AVAuthorizationStatusNotDetermined) {
            dispatch_semaphore_t done = dispatch_semaphore_create(0);
            [AVCaptureDevice requestAccessForMediaType:AVMediaTypeAudio completionHandler:^(BOOL yes) { dispatch_semaphore_signal(done); }];
            dispatch_semaphore_wait(done, dispatch_time(DISPATCH_TIME_NOW, 60 * NSEC_PER_SEC));
        }
        AVAuthorizationStatus s = [AVCaptureDevice authorizationStatusForMediaType:AVMediaTypeAudio];
        *microphone = s == AVAuthorizationStatusAuthorized ? 1 : s == AVAuthorizationStatusNotDetermined ? 0 : 2;
    }
}
