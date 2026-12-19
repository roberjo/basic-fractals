# Build the bootable disk image from source.
#   make        lint, assemble, tokenize and build dist/FRACTALS.dsk
#   make test   run the test suite (6502 simulation included, ~1 minute)
#   make clean

PYTHON ?= python3
CA65   ?= ca65
LD65   ?= ld65

BUILD := build
DIST  := dist

all: $(DIST)/FRACTALS.dsk $(DIST)/MANDEL.BIN

lint:
	$(PYTHON) tools/applesoft.py lint FRACTAL.BAS

$(BUILD)/%.o: asm/%.s | $(BUILD)
	$(CA65) $< -o $@ -l $(BUILD)/$*.lst

$(BUILD)/MANDEL.BIN: $(BUILD)/mandel.o asm/apple2.cfg
	$(LD65) -C asm/apple2.cfg -S 0x6000 -o $@ $<

$(BUILD)/BOOT.BIN: $(BUILD)/boot.o asm/apple2.cfg
	$(LD65) -C asm/apple2.cfg -S 0x0800 -o $@ $<

$(BUILD)/FRACTAL.TOK: FRACTAL.BAS tools/applesoft.py | $(BUILD)
	$(PYTHON) tools/applesoft.py tokenize $< $@

$(DIST)/FRACTALS.dsk: $(BUILD)/BOOT.BIN $(BUILD)/FRACTAL.TOK $(BUILD)/MANDEL.BIN tools/mkdisk.py | $(DIST)
	$(PYTHON) tools/mkdisk.py $(BUILD)/BOOT.BIN $(BUILD)/FRACTAL.TOK $(BUILD)/MANDEL.BIN $@

$(DIST)/MANDEL.BIN: $(BUILD)/MANDEL.BIN | $(DIST)
	cp $< $@

test: $(BUILD)/MANDEL.BIN $(BUILD)/BOOT.BIN
	$(PYTHON) -m unittest discover -s tests -v

$(BUILD) $(DIST):
	mkdir -p $@

clean:
	rm -rf $(BUILD)

.PHONY: all lint test clean
