import sys
from PyInstaller.archive.readers import CArchiveReader
a = CArchiveReader(sys.argv[1]); L = sorted(((v[1], v[2], k) for k, v in a.toc.items()), reverse=True)
print('TOTAL unpacked MB', round(sum(x[1] for x in L) / 1e6), 'files', len(L))
for c, u, k in L[:28]: print(f'BIG {c / 1e6:.1f} / {u / 1e6:.1f} MB {k}')
