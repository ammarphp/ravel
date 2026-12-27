# RestFrames, the recursive-jigsaw library, against the installed ROOT. Its own build files are too old for this ROOT, so its sources are compiled directly.
use detector
tar xf "$D"/src/RestFrames-*.tar.gz; cd RestFrames-*/
mkdir -p "$T"/{lib,include,etc/conda/activate.d}; cp -r inc/RestFrames "$T/include/"
printf '#pragma once\n#define PACKAGE_NAME "RestFrames"\n#define PACKAGE_VERSION "1.0.2"\n' > "$T/include/RestFrames/RestFrames_config.h"
ls src/*.cc | xargs -P "$J" -I{} sh -c "g++ -O2 -fPIC -I$T/include $(root-config --cflags) -c {} -o \$(basename {} .cc).o"
g++ -shared -o "$T/lib/libRestFrames.so" ./*.o $(root-config --glibs) -Wl,-rpath,"$CONDA_PREFIX/lib"
# Sourced by `use`, which is defined there. Sourcing in-env again would start `use restframes` without end.
printf 'use detector; export ROOT_INCLUDE_PATH="%s/include" LD_LIBRARY_PATH="%s/lib"\n' "$T" "$T" > "$T/etc/conda/activate.d/restframes.sh"
