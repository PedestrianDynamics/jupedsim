set -e
echo Using ${CC} and ${CXX}
numcpus=$(nproc)
cmake -S . -B build -DBUILD_TESTS=ON -DWERROR=ON -DBUILD_TOOLS=ON
cmake --build build --parallel "${numcpus}" --verbose
cmake --build build --target tests --parallel "${numcpus}" --verbose
