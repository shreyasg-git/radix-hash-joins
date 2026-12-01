# Experiment 3: a fair race. MonetDB's join against our joins doing the same job.
# Needs MonetDB built into ../install first (see ../setup.sh).
# Same flags as experiment 1 (../exp1-monetdb-join/Makefile), whose small
# connection file (src/monetdb_glue.h) this experiment includes unchanged.
CC ?= cc
MONETDB ?= $(abspath ../install)
CFLAGS ?= -O3 -std=gnu11 -Wall -Wextra -Wpedantic
PC = PKG_CONFIG_PATH=$(MONETDB)/lib/pkgconfig pkg-config
MDB_CFLAGS = -DNDEBUG $(shell $(PC) --cflags monetdb-gdk libxxhash openssl)
MDB_LIBS = $(shell $(PC) --libs monetdb-gdk) -Wl,-rpath,$(MONETDB)/lib -lm
TUNER = ../../tuner/src/tune.c
GLUE = ../exp1-monetdb-join/src/monetdb_glue.h

all: bin/fair_race

bin/fair_race: src/fair_race.c $(GLUE) $(TUNER)
	@mkdir -p bin
	$(CC) $(CFLAGS) $(MDB_CFLAGS) -o $@ src/fair_race.c $(MDB_LIBS)

test: bin/fair_race
	./bin/fair_race --test

clean:
	rm -rf bin

.PHONY: all test clean
