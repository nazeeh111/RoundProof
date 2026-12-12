CXXFLAGS = -O3 -std=c++17 -Wall -Wextra
CORE = vendor/log1pf.c vendor/expm1f.c
.PHONY: verify native regenerate oracles bench matrix timing freeze
verify: work/replay
	python3 check.py log1pmx proofs/log1pmx-fast.bin proofs/log1pmx-fast.json \
	 log1pmx proofs/log1pmx-off.bin proofs/log1pmx-off.json \
	 expm1mx proofs/expm1mx-fast.bin proofs/expm1mx-fast.json \
	 expm1mx proofs/expm1mx-off.bin proofs/expm1mx-off.json
	python3 negative.py

work/replay: replay.cpp
	mkdir -p work
	$(CXX) $(CXXFLAGS) $< -o $@

native: verify
	python3 livecheck.py

regenerate: work/replay
	python3 build.py log1pmx
	python3 build.py expm1mx

oracles:
	sh oracle.sh log1pmx
	sh oracle.sh expm1mx

bench: native
	shasum -c results/oracles.sha256
	clang -Wall -O3 -ffp-contract=off bench.c $(CORE) -o work/bench
	work/bench

matrix: work/replay
	python3 matrix.py matrix

timing: work/replay
	python3 matrix.py timing

freeze:
	sed 's|  check.py$$|  results/frozen/check.py|' results/freeze.sha256 | shasum -c -

.PHONY: compare
compare:
	mkdir -p work
	sed '/^int main/,$$d' replay.cpp > work/arithmetic.hpp
	$(CXX) $(CXXFLAGS) compare.cpp -o work/compare
	work/compare

.PHONY: demo
demo: work/replay
	python3 example.py
