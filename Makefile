CXXFLAGS ?= -O3 -Wall -Wextra -std=c++17
.PHONY: all test clean
all: _match.so _synthesize.so _geometry.so

_match.so: match.cpp
_synthesize.so: synthesize.cpp
_geometry.so: verify_geometry.cpp

_match.so _synthesize.so _geometry.so:
	$(CXX) $(CXXFLAGS) -fPIC -shared -o $@ $<

test: all
	python -m unittest discover -s tests -v

clean:
	rm -f _match.so _synthesize.so _geometry.so
