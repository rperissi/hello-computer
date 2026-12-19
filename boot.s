; ProDOS starts the first .SYSTEM in the directory at $2000.
.setcpu "6502"
.include "params.inc"
        jmp launch
        .byte $ee,$ee,0
launch: cld
        bit $c082
        ; Keep the screen blank until the player reveals the desktop.
        ; Leave text mode active so disk and memory errors are visible.
        jsr $fc58
        lda $fbb3
        cmp #6
        beq :+
        jmp fail
:       sec
        jsr $fe1f
.if GS
        bcs fail
.else
        bcs :+
.endif
        ; Both players restore these IIgs settings on Open-Apple-Q.
        lda $c022
        sta $84
        lda $c029
        sta $85
        lda $c036
        sta $86
        lda #$f0
        sta $c022
        lda $c034
        and #$0f
        sta $87
        lda $c034
        and #$f0
        sta $c034
.if GS
        ; ProDOS boot, not a GS/OS application. The three banks must be
        ; physically distinct before the show is loaded into them.
        .setcpu "65816"
        .a8
        lda #2
        sta f:$024000
        inc a
        sta f:$034000
        inc a
        sta f:$044000
        lda f:$024000
        cmp #2
        bne fail
        lda f:$034000
        cmp #3
        bne fail
        lda f:$044000
        cmp #4
        bne fail
.else
:
        ; 80STORE and HIRES make PAGE2 select auxiliary $2000-$3fff.
        ; A 1K 80-column card alone is not enough.
        ; Execute outside the switched range (the boot stub is at $2000).
        ldx #probe_end-probe-1
:       lda probe,x
        sta $0800,x
        dex
        bpl :-
        jsr $0800
        cpx #$aa
        bne fail
        cmp #$55
        bne fail
        jmp found
probe:
        sta $c001
        bit $c057
        bit $c054
        lda #$55
        sta $3800
        bit $c055
        lda #$aa
        sta $3800
        lda #$33
        sta $3c00       ; 1K auxiliary memory aliases $3800 here
        ldx $3800
        bit $c054
        lda $3800
        sta $c000
        rts
probe_end:
found:
.endif
        jsr $bf00
        .byte $c8
        .word open
        bcs fail
        lda open+5
        sta read+1
        sta close+1
        jsr $bf00
        .byte $ca
        .word read
        bcs fail
        jsr $bf00
        .byte $cc
        .word close
        bcs fail
        jmp $0800
fail:   bit $c082
        ldx #0
:       lda error,x
        beq :+
        ora #$80
        jsr $fded
        inx
        bne :-
:       jmp :-
open:   .byte 3
        .word filename,$1800
        .byte 0
read:   .byte 4,0
        .word $0800,$0600,0
close:  .byte 1,0
filename: .byte 14,"HELLO.COMPUTER"
error:
.if GS
        .byte "CHECK DISK OR IIGS MEMORY (512K MIN.)",13,0
.else
        .byte "CHECK DISK OR 128K II MEMORY",13,0
.endif
