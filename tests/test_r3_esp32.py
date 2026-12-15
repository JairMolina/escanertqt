import _aislamiento as iso
import base64
import hashlib
import json
import secrets
import unittest
from cryptography.hazmat.primitives import serialization,hashes
from cryptography.hazmat.primitives.asymmetric import ec,utils
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from app.database import db,inventario as inv
from app.services import esp32_firmware as fw,esp32_ota as ota,r2_enrollment as enroll
from app.main import app
from fastapi.testclient import TestClient
from test_esp32_ota import attestation


class R3Esp32Tests(unittest.TestCase):
    def setUp(self):
        db.init_db();self.operator='r3@test.invalid'
        self.pcb=inv.registrar_manual('R3','40',iso.num_unico())['pcbs'][0]
        self.pcb=inv.get_pcb(self.pcb['id']);self.mac=iso.mac_unica()
        self.peer=ec.generate_private_key(ec.SECP256R1())
        with db.transaction() as c:
            fw.ensure(c);row=c.execute("SELECT * FROM esp32_firmwares WHERE id='base-R3-v20-generic'").fetchone()
            _,_,layout=fw.inspect(bytes(row['image']),'R3')
            apphash=bytes(row['image'])[layout['end']-32:layout['end']].hex()
        self.info=dict(nombre='TQT-R3-V40-XXXX',hw='4.0',fw='2.0',mac=self.mac,ota_protocol=1,boot_valid=True,
                       enrollment=1,nonce=secrets.token_hex(16),enroll_key_id=enroll.key_id(),app_sha256=apphash,
                       device_pub=self.peer.public_key().public_bytes(serialization.Encoding.X962,serialization.PublicFormat.UncompressedPoint).hex())

    def assign(self):
        prepared=enroll.prepare(self.pcb['id'],'base-R3-v20',self.info,self.operator)
        with db.get_db() as c:key=bytes(c.execute('SELECT secret FROM esp32_unit_keys WHERE pcb=?',(self.pcb['id'],)).fetchone()['secret'])
        ticket=base64.b64decode(prepared['ticket']);nonce=bytes.fromhex(self.info['nonce']);mac=bytes.fromhex(self.mac.replace(':',''))
        peer_bytes=self.peer.public_key().public_bytes(serialization.Encoding.X962,serialization.PublicFormat.UncompressedPoint)
        sig=utils.encode_dss_signature(int.from_bytes(ticket[222:254],'big'),int.from_bytes(ticket[254:286],'big'))
        enroll.signing_key().public_key().verify(sig,enroll.LABEL+peer_bytes+nonce+mac+ticket[:222],ec.ECDSA(hashes.SHA256()))
        shared=self.peer.exchange(ec.ECDH(),ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(),ticket[1:66]))
        cipher_key=hashlib.sha256(enroll.LABEL+shared+nonce+mac).digest()
        profile=fw.PROFILE_V2.unpack(AESGCM(cipher_key).decrypt(ticket[66:78],ticket[78:222],enroll.LABEL+nonce+mac))
        self.assertEqual((profile[0],profile[1],profile[2].rstrip(b'\0'),profile[4].rstrip(b'\0'),profile[-1]),
                         (fw.MAGIC_R3,2,b'4.0',self.pcb['nombre'].encode(),key))
        self.assertNotIn(key,ticket)
        boot=attestation(dict(nombre=self.pcb['nombre'],hw='4.0',fw='2.0',app_sha256=self.info['app_sha256']),key,self.mac)
        boot['name_format']=2
        result=enroll.finish(prepared['id'],boot,self.operator)
        self.assertTrue(result['assigned']);self.assertFalse(inv.get_pcb(self.pcb['id']).get('firmware'))
        return key,boot

    def test_base_catalogue_and_exact_layout(self):
        data=fw.catalogue('40','R3');self.assertEqual(data['default_id'],'base-R3-v20')
        self.assertEqual(len(data['items']),2);self.assertEqual(fw.catalogue('30','R3')['items'],[])
        cap=ota.capability(self.pcb['id']);self.assertTrue(cap['needs_enrollment']);self.assertTrue(cap['eligible'])

    def test_http_contract_accepts_r3_and_numeric_base_version(self):
        client=TestClient(app,base_url='https://testserver')
        response=client.get('/api/esp32/firmwares?tipo=R3&hw=40')
        self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(response.json()['default_id'],'base-R3-v20')
        body=dict(firmware_id='base-R3-v20',device=self.info)
        response=client.post(f'/api/esp32/enroll/prepare/{self.pcb["id"]}',json=body)
        self.assertEqual(response.status_code,200,response.text)
        response=client.post(f'/api/esp32/enroll/prepare/{self.pcb["id"]}',json=dict(body,device=dict(self.info,fw='base')))
        self.assertEqual(response.status_code,422)

    def test_complete_enrollment_then_ota_same_version_and_verified_new_boot(self):
        key,boot=self.assign()
        # Assignment alone must not certify a firmware installation or persist its MAC.
        self.assertFalse(inv.get_pcb(self.pcb['id']).get('mac'))
        job=ota.prepare(self.pcb['id'],'base-R3-v20',boot,self.operator)
        self.assertFalse(job['migration_required'])
        verified=attestation(dict(nombre=self.pcb['nombre'],hw='4.0',fw='2.0',app_sha256=job['app_sha256']),key,self.mac,0x1F0000)
        result=ota.finish(job['job_id'],verified,self.operator)
        self.assertTrue(result['verified']);self.assertEqual(result['pcb']['firmware'],'2.0');self.assertEqual(result['pcb']['mac'],self.mac)

    def test_cross_model_base_and_target_rejected(self):
        raw=(fw.ROOT/'firmware/esp32_r3/BASE_GENERAL_R3_FW_2_0.bin').read_bytes()
        for kind in ('R1','R2'):
            with self.subTest(kind=kind):
                with self.assertRaises(ValueError):fw.normalize(raw,'r3.bin',kind)
        with self.assertRaises(ValueError):fw.normalize(raw,'r3.bin','R1','2.0')
        with self.assertRaises(ValueError):enroll.prepare(self.pcb['id'],'base-R2-v42',self.info,self.operator)

    def test_unknown_hash_hw_and_foreign_mac_rejected(self):
        for key,value in [('app_sha256','0'*64),('hw','3.0'),('fw','4.0')]:
            with self.subTest(field=key):
                with self.assertRaises(ValueError):enroll.prepare(self.pcb['id'],'base-R3-v20',dict(self.info,**{key:value}),self.operator)

    def test_unchanged_partition_or_bad_proof_never_registers(self):
        key,boot=self.assign();job=ota.prepare(self.pcb['id'],'base-R3-v20',boot,self.operator)
        meta=dict(nombre=self.pcb['nombre'],hw='4.0',fw='2.0',app_sha256=job['app_sha256'])
        for candidate in [attestation(meta,key,self.mac,0x10000),dict(attestation(meta,key,self.mac,0x1F0000),proof='0'*64),attestation(meta,key,self.mac,0x150000)]:
            with self.assertRaises(ValueError):ota.finish(job['job_id'],candidate,self.operator)
        self.assertFalse(inv.get_pcb(self.pcb['id']).get('firmware'))

    def test_stm32_r3_is_not_offered_esp32_ota(self):
        old=inv.registrar_manual('R3','30',iso.num_unico())['pcbs'][0]
        with self.assertRaises(ValueError):ota.capability(old['id'])

    def test_r3_mac_is_limited_to_hw40_and_preserved_on_rejected_edit(self):
        inv.set_mac(self.pcb['id'],self.mac)
        with self.assertRaises(ValueError):inv.editar_pcb(self.pcb['id'],version='30')
        kept=inv.get_pcb(self.pcb['id']);self.assertEqual((kept['version'],kept['mac']),('40',self.mac))


if __name__=='__main__':unittest.main()
