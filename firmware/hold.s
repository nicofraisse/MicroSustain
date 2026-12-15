/* MicroLab mk3 firmware 1.0.4.
   Experimental firmware. Installing it could permanently disable your keyboard.
   Recovery is not guaranteed. Use it entirely at your own risk.
   Labels are relative to the application LED driver. The gaps between
   modified regions are placeholders, not application bytes. */
.syntax unified
.thumb
.cpu cortex-m4
.text
led_entry:
    b.w lamp_filter
resume_led:
.org 0x132c6 - 0xd474
button_entry:
    b.w button_filter
resume_combinations:
.org 0x13328 - 0xd474
normal_button:
.org 0x13334 - 0xd474
button_return:
.org 0x14356 - 0xd474
send_cc:
.org 0x173ea - 0xd474
    /* The stock button jump table still points here for id 1. If a
       caller bypasses the normal filter, return via the stock epilogue
       without toggling or entering a different handler's stack frame. */
    pop {r4, r5, r6, pc}
button_filter:
    /* r4 points to the debounced event. Take Hold out of the combination
       recognizer so that Shift cannot swallow the corresponding release.
       Other buttons still go through their original dispatcher. */
    ldrh r3, [r4]
    cmp r3, #1
    beq hold
    cmp r0, #0
    beq.w normal_button
    ldr r3, [r0]
    b.w resume_combinations
hold:
    /* The former chord-mode octave backup is initialized to zero.
       0 = idle. 1..16 remember the down channel until release. */
    ldrb r2, [r4, #2]
    ldr r4, saved
    ldrb r3, [r4]
    cbz r2, release
    cbnz r3, done
    /* Do not emit a new press before the play layer is ready. */
    ldr r3, play_flags
    ldrb r3, [r3]
    lsls r3, r3, #31
    bpl done
    bl current_channel
    uxtb r1, r0
    adds r3, r1, #1
    strb r3, [r4]
    movs r3, #127
    b send
release:
    cbz r3, done
    subs r1, r3, #1
    movs r3, #0
    strb r3, [r4]
send:
    movs r2, #64
    ldr r0, midi_object
    bl send_cc
done:
    b.w button_return
.balign 4
saved:
    .word 0x20001a39
midi_object:
    .word 0x200005f8
play_flags:
    .word 0x20001a3c
.org 0x17440 - 0xd474
lamp_filter:
    /* Enforce darkness at the common LED output, including blink requests.
       Reproduce the original prologue before returning to the driver. */
    push {r3, r4, r5, lr}
    ldrh r3, [r0]
    cmp r3, #1
    bne other_lamp
    adr r1, dark
other_lamp:
    b.w resume_led
.balign 4
dark:
    .word 0
.org 0x189a8 - 0xd474
current_channel:
