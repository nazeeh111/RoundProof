CXXFLAGS = -O3 -std=c++17 -Wall -Wextra
CORE = vendor/log1pf.c vendor/expm1f.c
.PHONY: verify native regenerate oracles bench matrix timing freeze change offline-change
verify: work/replay
	python3 check.py log1pmx proofs/log1pmx-fast.bin proofs/log1pmx-fast.json \
	 log1pmx proofs/log1pmx-off.bin proofs/log1pmx-off.json \
	 expm1mx proofs/expm1mx-fast.bin proofs/expm1mx-fast.json \
	 expm1mx proofs/expm1mx-off.bin proofs/expm1mx-off.json
	python3 negative.py
	python3 session_test.py
	python3 check_grid.py
	python3 grid_test.py

work/replay: replay.cpp
	mkdir -p work
	$(CXX) $(CXXFLAGS) $< -o $@

native: verify
	python3 livecheck.py
	python3 optimize.py native log1pmx proofs/tight
	python3 optimize.py native expm1mx proofs/tight

work/arithmetic.hpp: replay.cpp
	mkdir -p work
	sed '/^int main/,$$d' replay.cpp > $@

work/tune: tune.cpp work/arithmetic.hpp
	$(CXX) $(CXXFLAGS) -Wno-unused-function $< -o $@

regenerate: work/replay work/tune
	python3 build.py log1pmx
	python3 build.py expm1mx
	python3 optimize.py generate log1pmx work/regenerated/tight
	python3 optimize.py generate expm1mx work/regenerated/tight
	diff -r proofs work/regenerated

change: work/replay
	python3 change.py

offline-change: work/replay
	python3 change.py --offline

oracles:
	sh oracle.sh log1pmx
	sh oracle.sh expm1mx

bench: native
	shasum -c results/oracles.sha256
	clang -Wall -O3 -ffp-contract=off bench.c $(CORE) -o work/bench
	work/bench 2> work/trials.csv

matrix: work/replay
	python3 matrix.py matrix

timing: work/replay work/tune
	python3 cost.py

.PHONY: original-timing
original-timing: work/replay
	python3 matrix.py timing

freeze:
	sed 's|  check.py$$|  results/frozen/check.py|' results/freeze.sha256 | shasum -c -
	shasum -c results/grid-freeze.sha256

.PHONY: compare
compare: work/arithmetic.hpp
	$(CXX) $(CXXFLAGS) compare.cpp -o work/compare
	work/compare

.PHONY: demo
demo: work/replay
	python3 example.py

.PHONY: mixed lemmas rational
mixed: work/replay
	shasum -c results/oracles.sha256
	clang -Wall -Wextra -O3 -ffp-contract=off test-loaded.c -o work/test-loaded
	python3 mixed.py

lemmas:
	python3 lemmas.py

rational:
	python3 rational.py

.PHONY: cross
cross: work/replay
	python3 cross.py

# Distribution targets for the standalone repository.
.PHONY: trace-check
verify: trace-check
trace-check: work/replay
	python3 trace_test.py

.PHONY: evidence paper patch-check
evidence:
	python3 evidence.py
	python3 supplement.py

paper: evidence
	sh paper/build.sh

patch-check:
	sh patch.sh --check

.PHONY: record
record: native
	python3 capture.py

.PHONY: explorer check-explorer
explorer:
	python3 explorer/build.py
	node explorer/art.cjs

check-explorer:
	python3 explorer/build.py --check
	node explorer/art.cjs --check
	node explorer/test.cjs

.PHONY: check-listings
check-listings:
	python3 explorer/listing.py

.PHONY: gappa linux-native
gappa:
	python3 lemmas/midpoint.py
	python3 lemmas/gappa.py

linux-native: work/replay check-listings
	python3 linux.py
