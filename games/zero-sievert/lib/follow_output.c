// Wine 11 configures capture I/O before selecting a device. Redirect only
// playback at that point, before Wine installs its format and render callback.
#include <AudioUnit/AudioUnit.h>
#include <CoreAudio/CoreAudio.h>
#include <dlfcn.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct Route {
    AudioUnit original;
    AudioUnit output;
    struct Route *next;
} Route;

static pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;
static Route *routes;

static AudioUnit lookup(AudioUnit unit, int remove) {
    AudioUnit result = unit;
    pthread_mutex_lock(&lock);
    for (Route **p = &routes; *p; p = &(*p)->next) {
        Route *r = *p;
        if (r->original == unit) {
            result = r->output;
            if (remove) {
                *p = r->next;
                free(r);
            }
            break;
        }
    }
    pthread_mutex_unlock(&lock);
    return result;
}

static int wine_playback(AudioUnit unit, void *caller) {
    Dl_info image;
    if (!dladdr(caller, &image) || !image.dli_fname) return 0;
    const char *name = strrchr(image.dli_fname, '/');
    if (strcmp(name ? name + 1 : image.dli_fname, "winecoreaudio.so")) return 0;
    AudioComponentDescription desc;
    AudioComponent component = AudioComponentInstanceGetComponent(unit);
    if (!component || AudioComponentGetDescription(component, &desc) ||
        desc.componentType != kAudioUnitType_Output ||
        desc.componentSubType != kAudioUnitSubType_HALOutput) return 0;
    UInt32 input = 1, size = sizeof(input);
    return !AudioUnitGetProperty(unit, kAudioOutputUnitProperty_EnableIO,
                                 kAudioUnitScope_Input, 1, &input, &size) && !input;
}

static int follow_default(AudioUnit unit) {
    AudioComponentDescription desc = {
        kAudioUnitType_Output, kAudioUnitSubType_DefaultOutput, kAudioUnitManufacturer_Apple, 0, 0
    };
    AudioComponent component = AudioComponentFindNext(NULL, &desc);
    if (!component) return 0;
    Route *r = calloc(1, sizeof(*r));
    if (!r) return 0;
    if (AudioComponentInstanceNew(component, &r->output)) {
        free(r);
        return 0;
    }
    r->original = unit;
    pthread_mutex_lock(&lock);
    r->next = routes;
    routes = r;
    pthread_mutex_unlock(&lock);
    fprintf(stderr, "[ZERO Sievert] Wine playback follows Core Audio default output.\n");
    return 1;
}

static OSStatus set_property(AudioUnit u, AudioUnitPropertyID id, AudioUnitScope scope,
                             AudioUnitElement element, const void *data, UInt32 size) {
    AudioUnit actual = lookup(u, 0);
    if (id == kAudioOutputUnitProperty_CurrentDevice && scope == kAudioUnitScope_Global &&
        element == 0 && size == sizeof(AudioDeviceID) && data &&
        (actual != u || (wine_playback(u, __builtin_return_address(0)) && follow_default(u))))
        return noErr;
    return AudioUnitSetProperty(actual, id, scope, element, data, size);
}

static OSStatus get_property(AudioUnit u, AudioUnitPropertyID id, AudioUnitScope scope,
                             AudioUnitElement element, void *data, UInt32 *size) {
    return AudioUnitGetProperty(lookup(u, 0), id, scope, element, data, size);
}

static OSStatus set_parameter(AudioUnit u, AudioUnitParameterID id, AudioUnitScope scope,
                              AudioUnitElement element, AudioUnitParameterValue v, UInt32 offset) {
    return AudioUnitSetParameter(lookup(u, 0), id, scope, element, v, offset);
}

static OSStatus get_parameter(AudioUnit u, AudioUnitParameterID id, AudioUnitScope scope,
                              AudioUnitElement element, AudioUnitParameterValue *v) {
    return AudioUnitGetParameter(lookup(u, 0), id, scope, element, v);
}

static OSStatus initialize(AudioUnit u) { return AudioUnitInitialize(lookup(u, 0)); }
static OSStatus uninitialize(AudioUnit u) { return AudioUnitUninitialize(lookup(u, 0)); }
static OSStatus start(AudioUnit u) { return AudioOutputUnitStart(lookup(u, 0)); }
static OSStatus stop(AudioUnit u) { return AudioOutputUnitStop(lookup(u, 0)); }

static OSStatus dispose(AudioComponentInstance u) {
    AudioUnit actual = lookup(u, 1);
    if (actual != u) AudioComponentInstanceDispose(actual);
    return AudioComponentInstanceDispose(u);
}

// Wine pulls from AudioUnitRender only for capture. Keep the render thread
// outside the route table and leave its microphone AudioUnit unchanged.
#define REDIRECT(fn, api) static const struct { __typeof__(&api) replacement, original; } \
    pair_##fn __attribute__((used, section("__DATA,__interpose"))) = {fn, api}

REDIRECT(set_property, AudioUnitSetProperty);
REDIRECT(get_property, AudioUnitGetProperty);
REDIRECT(set_parameter, AudioUnitSetParameter);
REDIRECT(get_parameter, AudioUnitGetParameter);
REDIRECT(initialize, AudioUnitInitialize);
REDIRECT(uninitialize, AudioUnitUninitialize);
REDIRECT(start, AudioOutputUnitStart);
REDIRECT(stop, AudioOutputUnitStop);
REDIRECT(dispose, AudioComponentInstanceDispose);
