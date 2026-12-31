// Run as an x86_64 executable named winecoreaudio.so to exercise Wine's
// property sequence. No microphone recording or system setting changes.
#include <AudioUnit/AudioUnit.h>
#include <CoreAudio/CoreAudio.h>
#include <stdio.h>
#include <stdlib.h>
#include <stdatomic.h>
#include <string.h>
#include <unistd.h>

#define CHECK(call) do { OSStatus err = (call); if (err) { \
    fprintf(stderr, "%s returned %d\n", #call, (int)err); exit(1); } } while (0)

static AudioDeviceID device(AudioObjectPropertySelector selector) {
    AudioObjectPropertyAddress addr = {selector, kAudioObjectPropertyScopeGlobal, 0};
    AudioDeviceID id;
    UInt32 size = sizeof(id);
    CHECK(AudioObjectGetPropertyData(kAudioObjectSystemObject, &addr, 0, NULL, &size, &id));
    return id;
}

static AudioUnit make_unit(int capture, AudioDeviceID id) {
    AudioComponentDescription desc = {
        kAudioUnitType_Output, kAudioUnitSubType_HALOutput, kAudioUnitManufacturer_Apple, 0, 0
    };
    AudioUnit u;
    CHECK(AudioComponentInstanceNew(AudioComponentFindNext(NULL, &desc), &u));
    if (capture) {
        UInt32 on = 1, off = 0;
        CHECK(AudioUnitSetProperty(u, kAudioOutputUnitProperty_EnableIO, kAudioUnitScope_Input, 1, &on, sizeof(on)));
        CHECK(AudioUnitSetProperty(u, kAudioOutputUnitProperty_EnableIO, kAudioUnitScope_Output, 0, &off, sizeof(off)));
    }
    CHECK(AudioUnitSetProperty(u, kAudioOutputUnitProperty_CurrentDevice, kAudioUnitScope_Global, 0, &id, sizeof(id)));
    return u;
}

static AudioDeviceID current(AudioUnit u) {
    AudioDeviceID id;
    UInt32 size = sizeof(id);
    CHECK(AudioUnitGetProperty(u, kAudioOutputUnitProperty_CurrentDevice, kAudioUnitScope_Global, 0, &id, &size));
    return id;
}

static atomic_uint callbacks;

static OSStatus silence(void *context, AudioUnitRenderActionFlags *flags,
                        const AudioTimeStamp *when, UInt32 bus, UInt32 frames, AudioBufferList *buffers) {
    (void)context; (void)when; (void)bus; (void)frames;
    for (UInt32 i = 0; i < buffers->mNumberBuffers; ++i) {
        AudioBuffer *b = &buffers->mBuffers[i];
        if (b->mData) memset(b->mData, 0, b->mDataByteSize);
    }
    *flags |= kAudioUnitRenderAction_OutputIsSilence;
    atomic_fetch_add(&callbacks, 1);
    return noErr;
}

int main(void) {
    AudioDeviceID input = device(kAudioHardwarePropertyDefaultInputDevice);
    AudioUnit playback = make_unit(0, device(kAudioHardwarePropertyDefaultOutputDevice));
    AudioUnit capture = make_unit(1, input);
    printf("input=%u capture=%u\n", input, current(capture));
    if (current(capture) != input) return 1;
    CHECK(AudioComponentInstanceDispose(capture));
    AURenderCallbackStruct cb = {silence, NULL};
    CHECK(AudioUnitSetProperty(playback, kAudioUnitProperty_SetRenderCallback,
                               kAudioUnitScope_Input, 0, &cb, sizeof(cb)));
    CHECK(AudioUnitInitialize(playback));
    CHECK(AudioOutputUnitStart(playback));
    for (int i = 0; i < 32; ++i) {
        usleep(250000);
        printf("system=%u playback=%u callbacks=%u\n",
               device(kAudioHardwarePropertyDefaultOutputDevice), current(playback),
               atomic_exchange(&callbacks, 0));
        fflush(stdout);
    }
    CHECK(AudioOutputUnitStop(playback));
    CHECK(AudioUnitUninitialize(playback));
    CHECK(AudioComponentInstanceDispose(playback));
    return 0;
}
