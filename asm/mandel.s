; ---------------------------------------------------------------------------
; MANDEL.S - 6502 fractal renderer for FRACTAL.BAS
;
; Loaded at $6000. Applesoft fills in the parameter block with POKEs and
; then does CALL 24576. Draws a 140x192 Mandelbrot or Julia set straight
; into hi-res page 1 ($2000-$3FFF), one "color pixel" (two screen pixels)
; per column.
;
; Math is signed fixed point, Q4.12 (4096 = 1.0). Multiplication uses the
; quarter-square trick:  a*b = f(a+b) - f(|a-b|),  f(n) = floor(n*n/4)
; with f() in a 512-entry table, so an 8x8 multiply is two table reads
; and a subtract instead of eight shift-and-add steps.
;
; Assemble: ca65 mandel.s && ld65 -C apple2.cfg -S 24576 -o MANDEL.BIN mandel.o
; ---------------------------------------------------------------------------

        .setcpu "6502"

; Zero page: $F0-$FF are saved on entry and restored on exit, so Applesoft
; gets its variables back no matter what we do with them.
ZA      = $F0           ; mul8 operand a
ZB      = $F1           ; mul8 operand b
PL      = $F2           ; mul8/sq8 result, low byte
S0      = $F3           ; 24-bit middle-term accumulator
S1      = $F4
S2      = $F5
MAL     = $F6           ; 16-bit operand A
MAH     = $F7
MBL     = $F8           ; 16-bit operand B
MBH     = $F9
PTR     = $FA           ; hi-res row base address
RL      = $FC           ; 16-bit result
RH      = $FD

KBD     = $C000
KBDSTRB = $C010

ONE     = $1000         ; 1.0 in Q4.12
QUARTER = $0400         ; 0.25
TWO_HI  = $20           ; high byte of 2.0

        .segment "CODE"

; ---- $6000: entry ---------------------------------------------------------
start:  jmp render

; ---- $6003: parameter block (BASIC POKEs these) ---------------------------
x0:     .res 3          ; $6003 left edge,   Q4.20 (frac byte, then Q4.12)
y0:     .res 3          ; $6006 top edge,    Q4.20
dx:     .res 3          ; $6009 column step, Q4.20 (added)
dy:     .res 3          ; $600C row step,    Q4.20 (subtracted)
maxit:  .res 1          ; $600F iteration limit (1-255)
mode:   .res 1          ; $6010 0 = Mandelbrot, 1 = Julia
jr:     .res 2          ; $6011 Julia constant, real, Q4.12
ji:     .res 2          ; $6013 Julia constant, imaginary, Q4.12
scheme: .res 1          ; $6015 color scheme 1-3
abortk: .res 1          ; $6016 out: key that stopped us (+128), or 0
iters:  .res 3          ; $6017 out: total iterations computed (24-bit)
        .byte "FRAC"    ; $601A signature, so BASIC can tell we're loaded

; ---- working storage ------------------------------------------------------
cx:     .res 3          ; current point, Q4.20
cy:     .res 3
cr:     .res 2          ; c used by the iteration, Q4.12
ci:     .res 2
zx:     .res 2          ; z
zy:     .res 2
ax:     .res 2          ; |zx|, |zy|
ay:     .res 2
x2:     .res 2          ; zx^2, zy^2
y2:     .res 2
c2:     .res 2          ; scratch for the interior test
cq:     .res 2
cnt:    .res 1
col:    .res 1
row:    .res 1
pal:    .res 1
code:   .res 1
zpsave: .res 16

; ===========================================================================
render:
        ldx #15
@save:  lda $F0,x
        sta zpsave,x
        dex
        bpl @save

        lda #0
        sta abortk
        sta iters
        sta iters+1
        sta iters+2
        jsr buildctab
        jsr clearhgr

        lda y0
        sta cy
        lda y0+1
        sta cy+1
        lda y0+2
        sta cy+2
        lda #0
        sta row

rowloop:
        ldx row
        lda rowlo,x
        sta PTR
        lda rowhi,x
        sta PTR+1
        lda x0
        sta cx
        lda x0+1
        sta cx+1
        lda x0+2
        sta cx+2
        lda #0
        sta col

colloop:
        jsr pixel               ; A = color code, 0 = leave black
        beq @skip
        jsr plot
@skip:  clc
        lda cx
        adc dx
        sta cx
        lda cx+1
        adc dx+1
        sta cx+1
        lda cx+2
        adc dx+2
        sta cx+2
        inc col
        lda col
        cmp #140
        beq @rowdone
        jmp colloop
@rowdone:

        sec
        lda cy
        sbc dy
        sta cy
        lda cy+1
        sbc dy+1
        sta cy+1
        lda cy+2
        sbc dy+2
        sta cy+2

        lda KBD                 ; key pressed? stop and hand it to BASIC
        bpl @nokey
        sta abortk
        sta KBDSTRB
        jmp done
@nokey: inc row
        lda row
        cmp #192
        beq done
        jmp rowloop

done:   ldx #15
@rest:  lda zpsave,x
        sta $F0,x
        dex
        bpl @rest
        rts

; ---------------------------------------------------------------------------
; pixel: escape-time for the point (cx,cy). Returns the color code in A
; (bit 0 = odd screen pixel, bit 1 = even screen pixel), 0 for black.
; ---------------------------------------------------------------------------
pixel:
        lda mode
        bne @julia
        lda cx+1                ; Mandelbrot: c = point, z = 0
        sta cr
        lda cx+2
        sta cr+1
        lda cy+1
        sta ci
        lda cy+2
        sta ci+1
        jsr interior            ; main cardioid or period-2 bulb?
        bcc @m
        lda #0
        rts
@m:     lda #0
        sta zx
        sta zx+1
        sta zy
        sta zy+1
        beq iterate             ; always

@julia: lda cx+1                ; Julia: z = point, c = constant
        sta zx
        lda cx+2
        sta zx+1
        lda cy+1
        sta zy
        lda cy+2
        sta zy+1
        lda jr
        sta cr
        lda jr+1
        sta cr+1
        lda ji
        sta ci
        lda ji+1
        sta ci+1

iterate:
        lda #0
        sta cnt
        beq @loop               ; always
@far:   jmp @esc                ; long-branch helper
@loop:
        ; ax = |zx|; escape now if |zx| >= 2 (then |z|^2 >= 4 anyway)
        lda zx
        ldx zx+1
        jsr abs16
        sta ax
        stx ax+1
        cpx #TWO_HI
        bcs @far
        lda zy
        ldx zy+1
        jsr abs16
        sta ay
        stx ay+1
        cpx #TWO_HI
        bcs @far

        lda ax                  ; x2 = zx^2
        sta MAL
        lda ax+1
        sta MAH
        jsr sqr16
        lda RL
        sta x2
        lda RH
        sta x2+1
        lda ay                  ; y2 = zy^2
        sta MAL
        lda ay+1
        sta MAH
        jsr sqr16
        lda RL
        sta y2
        lda RH
        sta y2+1

        clc                     ; x2 + y2 >= 4.0 ($4000)? escaped
        lda x2
        adc y2
        lda x2+1
        adc y2+1
        cmp #$40
        bcs @esc

        lda cnt                 ; out of iterations? call it inside
        cmp maxit
        bcs @inside

        lda ax                  ; R = |zx|*|zy|
        sta MAL
        lda ax+1
        sta MAH
        lda ay
        sta MBL
        lda ay+1
        sta MBH
        jsr mul16
        asl RL                  ; 2*|zx*zy|
        rol RH
        lda zx+1                ; signs differ? negate
        eor zy+1
        bpl @pos
        lda RL
        ldx RH
        jsr neg16
        sta RL
        stx RH
@pos:   clc                     ; zy = 2*zx*zy + ci
        lda RL
        adc ci
        sta zy
        lda RH
        adc ci+1
        sta zy+1
        sec                     ; zx = x2 - y2 + cr
        lda x2
        sbc y2
        sta RL
        lda x2+1
        sbc y2+1
        sta RH
        clc
        lda RL
        adc cr
        sta zx
        lda RH
        adc cr+1
        sta zx+1

        inc cnt
        inc iters
        bne @again
        inc iters+1
        bne @again
        inc iters+2
@again: jmp @loop

@esc:   ldx cnt
        lda ctab,x
        rts
@inside:
        lda #0
        rts

; ---------------------------------------------------------------------------
; interior: carry set if c = (cr,ci) is in the main cardioid or the
; period-2 bulb, where every point runs to the iteration limit. Skipping
; them is the single biggest speedup for the full view. Every operand is
; range-checked first so the fixed-point math never overflows.
;   cardioid: q = (x-1/4)^2 + y^2,  inside if q*(q + x - 1/4) < y^2/4
;   bulb:     inside if (x+1)^2 + y^2 < 1/16
; ---------------------------------------------------------------------------
interior:
        lda ci                  ; c2 = ci^2 (|ci| >= 2: nothing to find)
        ldx ci+1
        jsr abs16
        cpx #TWO_HI
        bcc @cok
        jmp @no
@cok:
        sta MAL
        stx MAH
        jsr sqr16
        lda RL
        sta c2
        lda RH
        sta c2+1

        sec                     ; cq = cr - 1/4
        lda cr
        sbc #<QUARTER
        sta cq
        lda cr+1
        sbc #>QUARTER
        sta cq+1
        lda cq
        ldx cq+1
        jsr abs16
        cpx #TWO_HI
        bcs @bulb
        sta MAL
        stx MAH
        jsr sqr16               ; R = (x-1/4)^2
        clc                     ; MA = q = R + c2
        lda RL
        adc c2
        sta MAL
        lda RH
        adc c2+1
        sta MAH
        cmp #TWO_HI
        bcs @bulb
        clc                     ; cq = q + (x-1/4)
        lda MAL
        adc cq
        sta cq
        lda MAH
        adc cq+1
        sta cq+1
        bmi @yes                ; q*(negative) < y^2/4 always
        cmp #TWO_HI
        bcs @bulb
        lda cq
        sta MBL
        lda cq+1
        sta MBH
        jsr mul16               ; R = q*(q + x - 1/4)
        lda c2+1                ; MB = c2/4
        lsr a
        sta MBH
        lda c2
        ror a
        sta MBL
        lsr MBH
        ror MBL
        lda RL                  ; R < c2/4 ?
        cmp MBL
        lda RH
        sbc MBH
        bcc @yes

@bulb:  clc                     ; cq = cr + 1
        lda cr
        adc #<ONE
        sta cq
        lda cr+1
        adc #>ONE
        sta cq+1
        lda cq
        ldx cq+1
        jsr abs16
        cpx #TWO_HI
        bcs @no
        sta MAL
        stx MAH
        jsr sqr16
        clc                     ; (x+1)^2 + y^2 < 1/16 ($0100)?
        lda RL
        adc c2
        lda RH
        adc c2+1
        beq @yes
@no:    clc
        rts
@yes:   sec
        rts

; ---------------------------------------------------------------------------
; abs16 / neg16: value in A (low) / X (high), result in A / X
; ---------------------------------------------------------------------------
abs16:  cpx #$80
        bcc absok
neg16:  eor #$FF
        clc
        adc #1
        pha
        txa
        eor #$FF
        adc #0
        tax
        pla
absok:  rts

; ---------------------------------------------------------------------------
; sqr16: R = MA^2 in Q4.12, for 0 <= MA < 2.0 ($2000)
; Shifting w = MA<<2 first makes the answer the top 16 bits of w*w, so no
; bit shifting is needed afterwards:  w = H*256 + L
;   w*w = H*H<<16 + 2*H*L<<8 + L*L       R = H*H + (2*H*L + hi(L*L)) >> 8
; ---------------------------------------------------------------------------
sqr16:  asl MAL
        rol MAH
        asl MAL
        rol MAH
        lda MAL                 ; S = hi(L*L)
        jsr sq8
        sta S0
        lda #0
        sta S1
        sta S2
        lda MAH                 ; S += 2*H*L
        sta ZB
        lda MAL
        jsr mul8
        tax
        clc
        lda PL
        adc S0
        sta S0
        txa
        adc S1
        sta S1
        lda #0
        adc S2
        sta S2
        clc
        lda PL
        adc S0
        sta S0
        txa
        adc S1
        sta S1
        lda S2
        adc #0
        sta S2
        lda MAH                 ; R = H*H + S>>8
        jsr sq8
        tax
        clc
        lda PL
        adc S1
        sta RL
        txa
        adc S2
        sta RH
        rts

; ---------------------------------------------------------------------------
; mul16: R = MA*MB in Q4.12, for 0 <= MA, MB < 2.0. Same idea as sqr16:
;   R = H1*H2 + (H1*L2 + L1*H2 + hi(L1*L2)) >> 8
; ---------------------------------------------------------------------------
mul16:  asl MAL
        rol MAH
        asl MAL
        rol MAH
        asl MBL
        rol MBH
        asl MBL
        rol MBH
        lda MBL                 ; S = hi(L1*L2)
        sta ZB
        lda MAL
        jsr mul8
        sta S0
        lda #0
        sta S1
        sta S2
        lda MBL                 ; S += H1*L2
        sta ZB
        lda MAH
        jsr mul8
        tax
        clc
        lda PL
        adc S0
        sta S0
        txa
        adc S1
        sta S1
        lda #0
        adc S2
        sta S2
        lda MBH                 ; S += L1*H2
        sta ZB
        lda MAL
        jsr mul8
        tax
        clc
        lda PL
        adc S0
        sta S0
        txa
        adc S1
        sta S1
        lda S2
        adc #0
        sta S2
        lda MBH                 ; R = H1*H2 + S>>8
        sta ZB
        lda MAH
        jsr mul8
        tax
        clc
        lda PL
        adc S1
        sta RL
        txa
        adc S2
        sta RH
        rts

; ---------------------------------------------------------------------------
; mul8: A*ZB -> A (high), PL (low), unsigned, by quarter squares.
; Clobbers X, Y.
; ---------------------------------------------------------------------------
mul8:   sta ZA
        clc
        adc ZB
        tax                     ; X = low byte of a+b
        bcs @big
        lda ZA
        sec
        sbc ZB
        bcs @d1
        eor #$FF                ; carry is clear: negate
        adc #1
@d1:    tay                     ; Y = |a-b|
        sec
        lda qlo,x
        sbc qlo,y
        sta PL
        lda qhi,x
        sbc qhi,y
        rts
@big:   lda ZA                  ; a+b >= 256: use the top half of the table
        sec
        sbc ZB
        bcs @d2
        eor #$FF
        adc #1
@d2:    tay
        sec
        lda qlo+256,x
        sbc qlo,y
        sta PL
        lda qhi+256,x
        sbc qhi,y
        rts

; sq8: A*A -> A (high), PL (low). n*n = f(2n). Clobbers X.
sq8:    asl a
        tax
        bcs @big
        lda qlo,x
        sta PL
        lda qhi,x
        rts
@big:   lda qlo+256,x
        sta PL
        lda qhi+256,x
        rts

; ---------------------------------------------------------------------------
; plot: light the color pixel at column col of the current row.
; A = color code: bit 0 = odd screen pixel (green/orange),
;                 bit 1 = even screen pixel (violet/blue), both = white.
; ---------------------------------------------------------------------------
plot:   ldx col
        lsr a
        sta code
        bcc @even
        ldy b1,x
        lda (PTR),y
        ora m1,x
        sta (PTR),y
@even:  lda code
        beq @done
        ldy b0,x
        lda (PTR),y
        ora m0,x
        sta (PTR),y
@done:  rts

; clearhgr: fill page 1 with black. Scheme 2 sets the palette bit in every
; byte so the colors come out orange/blue instead of green/violet.
clearhgr:
        ldx #$00
        lda scheme
        cmp #2
        bne @p
        ldx #$80
@p:     stx pal
        lda #$00
        sta PTR
        lda #$20
        sta PTR+1
        txa
        ldy #0
@l:     sta (PTR),y
        iny
        bne @l
        inc PTR+1
        ldx PTR+1
        cpx #$40
        bne @l
        rts

; buildctab: escape count -> color code, same rule as FRACTAL.BAS line 1900.
;   schemes 1, 2: (n mod 3) + 1      scheme 3: white on odd n, else black
buildctab:
        ldx #0                  ; n
        ldy #0                  ; n mod 3
@l:     lda scheme
        cmp #3
        bne @tri
        txa
        and #1
        beq @st
        lda #3
        bne @st
@tri:   tya
        clc
        adc #1
@st:    sta ctab,x
        iny
        cpy #3
        bne @n
        ldy #0
@n:     inx
        bne @l
        rts

; ---------------------------------------------------------------------------
; Tables, built by the assembler
; ---------------------------------------------------------------------------
        .align 256
qlo:                            ; f(n) = n*n/4, n = 0..511
        .repeat 512, I
        .byte <((I*I)/4)
        .endrepeat
qhi:
        .repeat 512, I
        .byte >((I*I)/4)
        .endrepeat
ctab:   .res 256

rowlo:                          ; hi-res row base addresses
        .repeat 192, RN
        .byte <($2000 + (RN .mod 8)*$400 + ((RN/8) .mod 8)*$80 + (RN/64)*$28)
        .endrepeat
rowhi:
        .repeat 192, RN
        .byte >($2000 + (RN .mod 8)*$400 + ((RN/8) .mod 8)*$80 + (RN/64)*$28)
        .endrepeat

; Column c covers screen pixels 2c (even) and 2c+1 (odd); 7 pixels a byte.
b0:     .repeat 140, CN
        .byte (2*CN)/7
        .endrepeat
m0:     .repeat 140, CN
        .byte 1 << ((2*CN) .mod 7)
        .endrepeat
b1:     .repeat 140, CN
        .byte (2*CN+1)/7
        .endrepeat
m1:     .repeat 140, CN
        .byte 1 << ((2*CN+1) .mod 7)
        .endrepeat
