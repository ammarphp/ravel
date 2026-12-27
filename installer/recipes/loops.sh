# The libraries that reduce loop integrals for MadGraph: OneLOop, Ninja and Collier. Golem95 is left out:
# it brings a second OneLOop that does not link beside the first, and MadGraph's standard choice (Ninja, Collier, CutTools) never calls it.
use build
for f in OneLOop-3.6.tgz ninja-1.2.1.tar.gz collier-1.2.9.tar.gz; do tar xf "$D/src/$f"; done
export CFLAGS=-fPIC FFLAGS=-fPIC FCFLAGS=-fPIC CXXFLAGS="-O2 -fPIC" LDFLAGS="-L$CONDA_PREFIX/lib"
mkdir -p "$T"/{lib,include}

cd OneLOop-3.6; rm -f ./*.o ./*.a ./*.mod
sed -i "s;#QPKIND = 16;QPKIND = 16;; s;FFLAGS = -O;FFLAGS = -O -fPIC;; s;FC = gfortran;FC = $FC;" Config
python ./create.py static; cp libavh_olo.a "$T/lib"; cp ./*.mod "$T/include"

cd ../ninja-1.2.1
./configure --prefix="$T" --enable-higher_rank --enable-quadninja --disable-shared --with-avholo="-L$T/lib -lavh_olo" FCINCLUDE="-I$T/include" \
  CXXFLAGS="-O2 -fcx-fortran-rules -fno-exceptions -fno-rtti" CPPFLAGS="-DNINJA_NO_EXCEPTIONS -fPIC"
make  # not in parallel: its Fortran modules depend on each other, and so do those of Collier
make install
mv "$T/lib/libninja.a" "$T/lib/libninja_cc.a"  # a Fortran program that links Ninja also needs these two
echo 'INPUT(-lninja_cc -lavh_olo -lstdc++)' > "$T/lib/libninja.a"

cd ../COLLIER-1.2.9/build
cmake -Dstatic=ON -DCMAKE_POLICY_VERSION_MINIMUM=3.5 -DCMAKE_Fortran_FLAGS=-fPIC ..
make
cp ../libcollier.a "$T/lib"; cp ../modules/*.mod "$T/include"
nm "$T/lib/libavh_olo.a" | grep avh_olo_qp_MOD > /dev/null  # with quadruple precision
