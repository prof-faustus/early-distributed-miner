CXX ?= g++
CXXFLAGS ?= -O2 -std=c++17 -pthread

all: early_miner

early_miner: early_miner.cpp
	$(CXX) $(CXXFLAGS) early_miner.cpp -o early_miner

# Win32 variant (MinGW): make win32
win32: early_miner_win32.cpp
	$(CXX) -O2 -std=c++11 early_miner_win32.cpp -static -o early_miner_win32

clean:
	rm -f early_miner early_miner_win32 *.exe
