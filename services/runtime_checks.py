"""Lightweight diagnostics: do not import stock SDKs or ML frameworks here."""
import sys
from importlib.metadata import version,PackageNotFoundError

def stock_runtime_error():
    found={}
    for name in ('vnstock','vnstock-oapi'):
        try:found[name]=version(name)
        except PackageNotFoundError:found[name]=None
    if found['vnstock']!='6.0.1' or found['vnstock-oapi']!='0.1.2':
        return {"success":False,"reason":"stock_runtime_incompatible",
                "error":"Môi trường Python chạy backend không khớp thư viện dữ liệu: cần vnstock 6.0.1 và vnstock-oapi 0.1.2. Dừng backend hiện tại và chạy .\\run.ps1 tại thư mục dự án.","versions":found}
    return None

def main():
    error=stock_runtime_error()
    print('Backend Python: '+sys.executable)
    if error:
        print(error['error']);print(error['versions']);return 1
    print('Stock runtime OK: vnstock 6.0.1 / vnstock-oapi 0.1.2. PhoBERT loads only on sentiment requests.')
    return 0

if __name__=='__main__':raise SystemExit(main())
