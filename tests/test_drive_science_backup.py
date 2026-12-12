import unittest
from tools.drive_science_backup import private,file_identity
from possibly.contract import ContractError
class TestDriveCheckpoint(unittest.TestCase):
    def test_owner_only(self):
        p=dict(ownedByMe=True,shared=False,trashed=False,permissions=[dict(type="user",role="owner")])
        self.assertTrue(private(p))
        for change in [dict(shared=True),dict(permissions=[]),dict(driveId="shared-drive"),dict(permissions=p["permissions"]+[dict(type="anyone",role="reader")])]:
            self.assertFalse(private({**p,**change}))
    def test_hash_and_folder_binding(self):
        digest="a"*64;name="science-"+digest+".sqlite";folder="private-folder"
        m=dict(ownedByMe=True,shared=False,trashed=False,permissions=[dict(type="user",role="owner")],name=name,parents=[folder],size="123",sha256Checksum=digest,mimeType="application/octet-stream")
        file_identity(m,folder,name,digest,123)
        for change in [dict(sha256Checksum="b"*64),dict(size="124"),dict(parents=["wrong-folder"]),dict(shared=True)]:
            with self.assertRaises(ContractError):file_identity({**m,**change},folder,name,digest,123)
