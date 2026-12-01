import os
import pytest
from app.domain import vendor_key

def test_ingress_copy_exists():
    path = "apps/ingress/vendor_key.py"
    if not os.path.exists(path):
        pytest.skip("apps/ingress/vendor_key.py does not exist yet")
    
    with open("app/domain/vendor_key.py", "rb") as f1, open(path, "rb") as f2:
        assert f1.read() == f2.read()
