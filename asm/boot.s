; ---------------------------------------------------------------------------
; BOOT.S - DOS-free boot loader for the FRACTALS disk
;
; The disk carries no Apple DOS (that's Apple's code, not ours to ship), so
; this 512-byte loader does the whole job itself:
;
;  1. The Disk II boot ROM loads physical sectors 0-1 of track 0 to $0800
;     (byte $0800 says how many) and jumps to $0801.
;  2. We copy a small "hook" into page 2, point the keyboard input vector
;     (KSW) at it and cold-start Applesoft at $E000. Cold start sets up
;     Applesoft's zero page and may scribble on memory as it sizes it,
;     which is why nothing is loaded yet.
;  3. Applesoft prints its ] prompt and asks for a key, which calls our
;     hook. The hook re-reads these two boot sectors with the ROM's
;     sector reader ($Cn5C); the ROM jumps to $0801 again and a flag in
;     page 2 sends us to phase 2.
;  4. Phase 2 steps the head and reads the payload: the tokenized
;     program to $4000 (staging) and MANDEL.BIN to $6000.
;  5. The hook copies the program to $0801, sets Applesoft's pointers and
;     HIMEM ($6000, to protect MANDEL.BIN), then "types" R U N <return>
;     and puts the real keyboard back.
;
; mkdisk.py patches nbas/nml/blen below and lays the payload out from
; track 0, sector 2 onward, in physical sector order.
; ---------------------------------------------------------------------------

        .setcpu "6502"

INIT    = $FB2F         ; text mode, full window
HOME    = $FC58
COUT    = $FDED
SETKBD  = $FE89         ; KSW -> keyboard
SETVID  = $FE93         ; CSW -> screen
WAIT    = $FCA8         ; delay of about (26 + 27A + 5A^2)/2 cycles
COLD    = $E000         ; Applesoft cold start
KSWL    = $38
KSWH    = $39
KEYIN   = $FD1B

HOOK    = $0220         ; hook code runs here (Applesoft's input buffer,
                        ; of which only the 4 bytes of RUN<cr> get used)
V_SLOT  = $02F0         ; slot * 16
V_STATE = $02F1         ; 0 = hook not called yet
V_SAVX  = $02F2
V_SAVY  = $02F3
V_IDX   = $02F4         ; next char of "RUN" to type
V_NBAS  = $02F5
V_BLEN  = $02F6         ; 2 bytes
V_ROMV  = $02F8         ; 2 bytes: $Cn5C, the ROM sector reader
V_FLAG1 = $02FA         ; $C5 $3A while the boot sectors are re-read
V_FLAG2 = $02FB

STAGE   = $40           ; program is staged at $4000
MLPAGE  = $60           ; MANDEL.BIN lives at $6000

.macro  hibyte_str str
        .repeat .strlen(str), I
        .byte .strat(str, I) | $80
        .endrepeat
.endmacro

        .segment "CODE"

        .byte 2                 ; $0800: boot ROM loads sectors 0 and 1
        jmp (vec)               ; $0801: the ROM comes back here every read
nbas:   .byte 0                 ; $0804: pages of tokenized program
nml:    .byte 0                 ; $0805: pages of MANDEL.BIN
blen:   .word 0                 ; $0806: program length in bytes
vec:    .word stagea            ; $0808

; ---- first boot, or the hook's re-read? ----------------------------------
stagea:
        lda V_FLAG1
        cmp #$C5
        bne first
        lda V_FLAG2
        cmp #$3A
        bne first
        jmp phase2

first:  stx V_SLOT              ; the ROM leaves slot*16 in X
        jsr SETVID              ; PR#6 boots by pointing CSW at $C600:
        jsr SETKBD              ; printing before this re-enters the boot ROM
        jsr INIT
        jsr HOME
        ldy #0
@msg:   lda banner,y
        beq @copy
        jsr COUT
        iny
        bne @msg
@copy:  ldy #0
@cp:    lda hookimg,y
        sta HOOK,y
        iny
        cpy #<(hookend - hook)
        bne @cp
        lda #0
        sta V_STATE
        sta V_IDX
        lda #<HOOK
        sta KSWL
        lda #>HOOK
        sta KSWH
        jmp COLD

banner: .byte $8D
        hibyte_str "APPLE II FRACTAL EXPLORER"
        .byte $8D
        hibyte_str "LOADING..."
        .byte $8D, 0

; ---- phase 2: read the payload --------------------------------------------
phase2: lda #0
        sta V_FLAG1
        sta V_FLAG2
        sta $0800               ; make the ROM return after every sector
        sta k
        sta curtrk
        sta curht
        lda nbas
        sta V_NBAS
        lda blen
        sta V_BLEN
        lda blen+1
        sta V_BLEN+1
        clc
        lda nbas
        adc nml
        sta total
        lda #<cont
        sta vec
        lda #>cont
        sta vec+1

next:   lda k
        cmp total
        beq finish
        clc                     ; payload page k is at absolute sector k+2
        adc #2
        pha
        and #$0F
        sta $3D                 ; physical sector wanted
        pla
        lsr a
        lsr a
        lsr a
        lsr a
        sta $41                 ; track wanted
        cmp curtrk
        beq @here
        sta curtrk
        jsr seek
@here:  lda k
        cmp nbas
        bcs @ml
        adc #STAGE              ; carry is clear
        bne @set
@ml:    sbc nbas                ; carry is set
        clc
        adc #MLPAGE
@set:   sta $27
        lda #0
        sta $26
        ldx V_SLOT
        stx $2B
        jmp (V_ROMV)            ; reads, then jumps to $0801 -> cont
cont:   inc k
        jmp next

finish: ldx V_SLOT
        lda $C088,x             ; drive motor off
        jmp copier

; seek: step the head out to track A, one half-track at a time
seek:   asl a
        sta target
@lp:    lda curht
        cmp target
        beq @done
        inc curht
        lda curht               ; next phase on
        jsr phon
        lda #$56                ; ~20 ms
        jsr WAIT
        lda curht               ; previous phase off
        sec
        sbc #1
        jsr phoff
        jmp @lp
@done:  lda #$56
        jsr WAIT
        lda curht
        ; fall through
phoff:  and #3
        asl a
        ora V_SLOT
        tax
        lda $C080,x
        rts
phon:   and #3
        asl a
        ora V_SLOT
        tax
        lda $C081,x
        rts

k:      .byte 0
total:  .byte 0
curtrk: .byte 0
curht:  .byte 0
target: .byte 0

; ---- the hook, assembled to run at HOOK ------------------------------------
hookimg:
        .org HOOK
hook:   stx V_SAVX              ; GETLN needs X and Y back
        sty V_SAVY
        lda V_STATE
        bne feed
        inc V_STATE
        lda #$C5                ; re-read the boot sectors via the ROM
        sta V_FLAG1
        lda #$3A
        sta V_FLAG2
        lda #0
        sta $26
        sta $3D
        sta $41
        lda #$08
        sta $27
        lda V_SLOT
        sta $2B
        tax
        lsr a
        lsr a
        lsr a
        lsr a
        ora #$C0
        sta V_ROMV+1
        lda #$5C
        sta V_ROMV
        jmp (V_ROMV)

copier: lda #$00                ; program: $4000 -> $0801
        sta $06
        lda #STAGE
        sta $07
        lda #$01
        sta $08
        lda #$08
        sta $09
        ldx V_NBAS
        ldy #0
@l:     lda ($06),y
        sta ($08),y
        iny
        bne @l
        inc $07
        inc $09
        dex
        bne @l
        lda #0
        sta $0800
        clc                     ; VARTAB = PRGEND = $0801 + length
        lda #$01
        adc V_BLEN
        sta $69
        sta $AF
        lda #$08
        adc V_BLEN+1
        sta $6A
        sta $B0
        lda #$00                ; HIMEM: 24576
        sta $73
        lda #MLPAGE
        sta $74

feed:   ldx V_IDX               ; type the next character of RUN<cr>
        lda runtxt,x
        inc V_IDX
        cpx #3
        bne @r
        ldx #<KEYIN             ; last one: give the keyboard back
        stx KSWL
        ldx #>KEYIN
        stx KSWH
@r:     ldx V_SAVX
        ldy V_SAVY
        rts
runtxt: .byte $D2, $D5, $CE, $8D
hookend:
