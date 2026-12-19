; HELLO.COMPUTER. Standalone ProDOS 8 binary at $0800. No firmware calls
; during playback. The show clock counts retraces during blits as well
; as between them. Only speaker pitch uses a cycle-counted delay.
.include "params.inc"
.if GS
        .setcpu "65816"
        .a8
        .i8
.else
        .setcpu "6502"
.endif
src     = $70
dst     = $73
op      = $76
phase   = $77
elapsed = $78
cue     = $79
remain  = $7a
mode    = $7b
ready   = $7c
sync    = $7d
held    = $80                  ; last shortcut letter, not the Apple key
pitch   = $81
guard   = $82                  ; 16-bit quiet time left, in refreshes
oldtext = $84                  ; IIgs settings saved by HELLO.SYSTEM
oldvideo= $85
oldspeed= $86
border  = $87
GRACE   = 5*60
.if GS
address = dst
.else
address = $7e
.endif
LO      = $4000
HI      = $4100
REGION  = $4200
DELAY   = $4300
entry:
        cld
        jsr $bf00
        .byte $c8
        .word open
        bcs failed
        lda open+5
        sta read+1
        sta close+1
        jmp assets
failed: bit $c082
        lda #$a1
        jsr $fded
halt:   jmp halt
; Read A pages to the page starting at X.
fetch:  sta read+5
        stx read+3
        jsr $bf00
        .byte $ca
        .word read
        bcs failed
        lda read+7
        cmp read+5
        bne failed
        rts
finish: jsr $bf00
        .byte $cc
        .word close
        sei
        bit $c082
        rts
; Reapply after disk I/O, preserving the clock control bits.
black:  lda $c034
        and #$f0
        sta $c034
        rts
open:   .byte 3
        .word name,$0e00
        .byte 0
read:   .byte 4,0
        .word $4000,0,0
close:  .byte 1,0
name:   .byte 6,"FRAMES"
assets:
.if GS
        ; Two 24K reads per bank. MVN changes DBR; always restore it for MLI.
        lda #2
        sta move+1
bank:   lda #0
        sta block+2
half:   lda #$60
        ldx #$40
        jsr fetch
        php
        sei
        phb
        clc
        xce
        rep #$30
        .a16
        .i16
        ldx #$4000
block:  ldy #0
        lda #$5fff
move:   mvn #$00,#$02
        sec
        xce
        .a8
        .i8
        plb
        plp
        lda block+2
        bne nextbank
        lda #$60
        sta block+2
        bra half
nextbank:
        inc move+1
        lda move+1
        cmp #5
        bne bank
        lda #4
        ldx #$40
        jsr fetch
        jsr finish
        clc
        xce
        lda $c036
        ora #$80
        sta $c036
        jsr black
        ; Select linear SHR mapping *before* the first E1 pixels, SCBs and
        ; palette writes. Leave SHR display off until the desktop is ready.
        lda #$41
        sta $c029
        ldx #0
        lda #0
:       sta f:$e19d00,x
        inx
        bne :-
        ldx #31
:       lda palette,x
        sta f:$e19e00,x
        dex
        bpl :-
        lda #$e1
        sta dst+2
.else
        ; Fill both auxiliary $D000 banks. No calls or stack use while
        ; ALTZP selects the auxiliary stack. Leave main LC for ProDOS.
        lda #$10
        ldx #$40
        jsr fetch
        php
        sei
        sta $c009
        bit $c083
        bit $c083
        ldx #$10
        bne auxcopy
morelc:
        ldx #$40
        lda #$30
        jsr fetch
        php
        sei
        sta $c009
        bit $c08b
        bit $c08b
        ldx #$30
auxcopy:
        lda #$40
        sta getlc+2
        lda #$d0
        sta putlc+2
        ldy #0
getlc:  lda $4000,y
putlc:  sta $d000,y
        iny
        bne getlc
        inc getlc+2
        inc putlc+2
        dex
        bne getlc
        sta $c008
        bit $c082
        plp
        lda putlc+2
        cmp #$e0
        beq morelc
        ; Store extra pose data below the auxiliary video page.
        ; The MLI buffer at $0e00 is in main memory.
        ldx #$40
        lda #$12
        jsr fetch
        ldx #$12
        lda #$0e
        jsr toaux
        lda #$40
        tax
        jsr fetch
        lda #$40
        tax
        jsr toaux
        lda #$40
        tax
        jsr fetch
        ldx #$40
        lda #$80
        jsr toaux
        ldx #$40
        lda #$7f
        jsr fetch
        jsr finish
        lda $fbc0
        bne :+
        ; IIc: enable VBL with the IOU switches visible, then select DHR.
        sta $c07f
        bit $c05b
        lda #$4c
        sta clock
        lda #<iic
        sta clock+1
        lda #>iic
        sta clock+2
:       sec
        jsr $fe1f
        bcs :+
        lda #$80
        sta polarity+1
        jsr black
        lda $c029
        ora #$20
        sta $c029
:       bit $c08b
        ldy #0
        ; RAMRD also switches instruction fetches. Mirror the entire code,
        ; including the machine-specific clock patch, before enabling it.
        sta $c005
:       lda $0800,y
        sta $0800,y
        lda $0900,y
        sta $0900,y
        lda $0a00,y
        sta $0a00,y
        lda $0b00,y
        sta $0b00,y
        lda $0c00,y
        sta $0c00,y
        lda $0d00,y
        sta $0d00,y
        iny
        bne :-
        sta $c004
        sta $c07e
        bit $c057
        bit $c052
        bit $c054
        sta $c001
        bit $c05e
.endif
        bit $c010
        lda #0
        sta held
        sta phase
        sta ready
        lda #1
        sta mode
restart:
        lda #0
        sta remain
        sta cue
        sta guard
        sta guard+1
dispatch:
        ldx cue
        lda DELAY,x
        ; The title uses all eight bits. Include the closing note and
        ; draw time in its deadline so the repeated demo stays in sync.
        cpx #COUNT-1
        beq :+
        and #$7f
:       clc
        adc remain
        sta remain
        ; Each attack leads exactly one update. Charge both the note
        ; and the blit against the same retrace deadline.
        cpx #CHIRP
        bcc silent
        cpx #COUNT-1
        beq closechord
        bcs silent
        ldx #14
        ldy #0
        beq note
closechord:
        ldx #35
        ldy #168
note:
        jsr play
        ldx cue
silent:
        lda REGION,x
.if GS
        sta src+2
.else
        tay
.endif
        lda LO,x
        pha
        lda HI,x
        tax
        pla
.if GS
        sta src
        stx src+1
.else
        cpy #1
        bne :+
        sta $c003
:       cpy #7
        bne :+
        bit $c083
        ldy #3
:       cpy #3
        bne :+
        ; No stack or ZP accesses across ALTZP until the new bank is ready.
        tay
        lda phase
        sta $c009
        sta phase
        tya
:       sta src
        stx src+1
.endif
        lda #0
        sta elapsed
        jsr draw
        ldx elapsed
        lda phase
.if !GS
        sta $c008
        sta $c002
        bit $c08b
        sta phase
        bit $c054
.endif
        lda ready
        bne subtract
.if GS
        lda #$c1
        sta $c029
.else
        sta $c00d
        bit $c050
.endif
        lda #$ac
        sta ready
        ldx #0
subtract:
        stx elapsed
        lda remain
        sec
        sbc elapsed
        sta remain
        lda cue
        sta sync
        cmp #BEEP
        beq low
        cmp #COUNT-1
        bcc wait
        beq reveal
        jsr tickguard
        jmp wait
low:    ldx #102
        ldy #206
        jsr play
        jmp wait
reveal: jsr protect
wait:
        jsr readkey
        beq check
        cmp #'Q'
        bne :+
        jmp quit
:       cmp #'H'
        beq shortcut
        cmp #'I'
        beq shortcut
        cmp #'D'
        bne ordinary
shortcut:
        bit $c010
        sta held
        cmp #'D'
        beq demo
        jsr info
        lda held
        cmp #'D'
        bne wait
demo:
        lda mode
        eor #1
        sta mode
        ; Start the first demo interval with a fully drawn desktop.
        lda #0
        sta ready
        jmp restart
ordinary:
        ldx mode
        beq discard
        ldx cue
        cpx #TURN
        bcc typing
        cpx #COUNT-1
        bcc discard
        lda guard
        ora guard+1
        bne extra
        bit $c010
        jmp restart
extra:  jsr protect
discard:
        bit $c010
check:  lda remain
        beq advance
        bpl countdown
        ldx cue
        cpx #COUNT-1
        bne advance
countdown:
        lda #0
        sta elapsed
        jsr clock
        lda elapsed
        beq wait
        dec remain
        jsr tickguard
        jmp wait
typing: lda DELAY,x
        bpl check
accept: bit $c010
        lda #0
        sta remain
        jmp next
advance:
        ldx cue
        cpx #COUNT-1
        beq next
        lda mode
        beq next
        lda DELAY,x
        bpl next
        jmp wait
next:   inc cue
        lda cue
        cmp #LIMIT
        bne resume
        ldx mode
        beq startover
        lda #COUNT
        sta cue
resume: jmp dispatch
startover:
        jmp restart

protect:lda #<GRACE
        sta guard
        lda #>GRACE
        sta guard+1
        rts
tickguard:
        lda guard
        ora guard+1
        beq guarded
        lda guard
        sec
        sbc elapsed
        sta guard
        bcs guarded
        lda guard+1
        beq expired
        dec guard+1
guarded:rts
expired:sta guard
        rts

play:   stx pitch
        lda #0
        sta elapsed
.if !GS
        ; The 140K disk also boots on a IIgs. Its inverted VBL patch
        ; identifies that machine; only slow it down for speaker edges.
        lda polarity+1
        beq edge
.endif
        lda $c036
        pha
        and #$7f
        sta $c036
        ; 37 + 5*X cycles per edge with a stable VBL flag. Polling the
        ; clock inside the delay keeps speaker time in the cue budget.
edge:   bit $c030
        ldx pitch
:       dex
        bne :-
        jsr clock
        dey
        bne edge
.if !GS
        lda polarity+1
        beq charged
.endif
        pla
        sta $c036
charged:
        lda remain
        sec
        sbc elapsed
        sta remain
        rts

; Solid spans and SHR literals have an explicit delta (0 = absolute).
; DHGR literal opcodes are themselves deltas (126 = absolute).
.macro readbyte
.if GS
        lda [src],y
.else
        lda (src),y
.endif
.endmacro
.macro writebyte
.if GS
        sta [dst],y
.else
        sta (dst),y
.endif
.endmacro
draw:   ldy #0
        readbyte
        bne :+
        rts
:       sta op
.if !GS
        cmp #126
        beq absolute
        bcc relative
.endif
        iny
        readbyte
        beq absolute
relative:
        clc
        adc address
        sta address
        bcc :+
        inc address+1
:       iny
        tya
        bne payload
absolute:
        iny
        readbyte
        sta address
        iny
        readbyte
        sta address+1
        iny
        tya
payload:
        clc
        adc src
        sta src
        bcc :+
        inc src+1
:
.if !GS
        ; Two scanlines share a table entry. Select the plane and add
        ; $400 for the odd line. No span crosses the end of a row.
        ldx address+1
        lda rowhi,x
        bit address
        bvc mainplane
        bit $c055
        jmp plane
mainplane:
        bit $c054
plane:  bit address
        bpl even
        clc
        adc #4
even:   sta dst+1
        lda address
        and #63
        clc
        adc rowlo,x
        sta dst
.endif
        lda op
        bmi white
        cmp #127
        beq solid
.if GS
        tay
        dey
literal:
        readbyte
        writebyte
        dey
        bpl literal
        lda op
.else
        ; Only the final byte carries the high bit. Strip it in place.
        ldy #$ff
literal:iny
        readbyte
        writebyte
        bpl literal
        and #$7f
        writebyte
        iny
        tya
.endif
forward:
        clc
        adc src
        sta src
        bcc :+
        inc src+1
:       jsr clock
        jmp draw
solid:  ldy #0
        readbyte
        tax
        iny
        readbyte
        dex
        pha
        txa
        tay
        pla
:       writebyte
        dey
        bpl :-
        lda #2
        bne forward
white:  and #127
        tay
        dey
.if GS
        lda #$dd
.else
        lda #$7f
.endif
:       writebyte
        dey
        bpl :-
        jsr clock
        jmp draw
clock:  lda $c019
.if GS
        eor #$80
.else
polarity:eor #0
.endif
        and #$80
        cmp phase
        beq done
        sta phase
        cmp #0
        bne done
        inc elapsed
done:   rts
.if GS
palette:.incbin "palette.bin"
.else
iic:    nop
        nop
        bit $c019
        bpl done
        bit $c070
        inc elapsed
        rts
toaux:  sta put+2
        lda #$40
        sta get+2
        ldy #0
        php
        sei
page:   sta $c005
get:    lda $4000,y
put:    sta $4000,y
        iny
        bne get
        sta $c004
        inc get+2
        inc put+2
        dex
        bne page
        plp
        rts
rowlo:
        .repeat 96,I
        .byte <($2000+(I/32)*40+((I/4) .mod 8)*128)
        .endrepeat
rowhi:
        .repeat 96,I
        .byte >($2000+(I .mod 4)*2048+((I/4) .mod 8)*128)
        .endrepeat
.endif
; Return 0 for no new key, 1 for typing, or the Open-Apple letter.
; $C010 reports the regular keys, independent of the Apple modifier.
; It also clears the strobe, so only check release while filtering a
; repeat, after checking $C000 for a different letter first.
readkey:
        lda $c000
        bpl idle
        and #$5f
        beq plain
        cmp held
        beq release
        bit $c061
        bpl plain
        cmp #0
        rts
plain:  lda #1
        rts
idle:   ldx held
        beq nokey
release:bit $c010
        bmi nokey
        lda #0
        sta held
nokey:  lda #0
        rts

; The text page is independent of both graphics modes. Write it while
; hidden, then switch displays without advancing the animation clock.
info:   ldx #39
:       .include "info.inc"
        dex
        bpl :-
.if GS
        lda #$41
        sta $c029
.else
        sta $c00c
        bit $c051
.endif
        ; A fresh H/I dismisses Help, D switches modes, Q still quits.
:       jsr readkey
        beq :-
        bit $c010
        cmp #'Q'
        beq quit
        sta held
.if GS
        lda #$c1
        sta $c029
.else
        sta $c00d
        bit $c050
.endif
        rts
quit:   bit $c010
.if GS
        sec
        xce
.else
        sta $c00c
        bit $c05f
        sta $c000
        bit $c056
        bit $c082
        lda $fbc0
        bne :+
        ; IIc: disable the vertical blank interrupt before CLI.
        sta $c07f
        bit $c05a
        bit $c070
        sta $c07e
:       lda polarity+1
        beq text
.endif
        lda oldspeed
        sta $c036
        lda oldvideo
        sta $c029
        lda oldtext
        sta $c022
        lda $c034
        and #$f0
        ora border
        sta $c034
text:   bit $c051
        jsr $fc58
        cli
        jsr $bf00
        .byte $65
        .word quitparams
        jmp failed
quitparams:
        .byte 4,0,0,0,0,0,0
info_extra:
        .incbin "info-extra.bin"
.assert *-entry <= $600,error,"Player overlaps the MLI buffer"
