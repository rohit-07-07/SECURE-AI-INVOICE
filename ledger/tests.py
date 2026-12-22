import io,secrets,pyotp
from unittest.mock import patch
from django.db import connection
from django.test import TestCase,Client
from django.contrib.auth.hashers import make_password
from PIL import Image
from .models import Account, Invoice
from .finance import Bill,validate,valid_gstin
from .documents import render,scan

class Security(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.password=secrets.token_urlsafe()
        hashed=make_password(cls.password)
        cls.people={}
        for name,role,company,supplier in [
            ('s','supplier','One','Alpha'),('other','supplier','One','Beta'),
            ('foreign','supplier','Two','Alpha'),('a','approver','One',''),
            ('b','approver','One',''),('c','clerk','One',''),('admin','admin','One','')]:
            cls.people[name]=Account.objects.create(name=name,role=role,company=company,state='27',
                supplier=supplier,password=hashed,otp=pyotp.random_base32())
        cls.bill=dict(supplier='Alpha',address='Mumbai',gstin='27AAPFU0939F1ZV',number='A1',date='2026-01-01',
            lines=[dict(description='Steel',hsn='7200',quantity='2',price='50000',amount='100000')],
            cgst='9000',sgst='9000',igst='0',total='118000')
        cls.row=Invoice.objects.create(company='One',supplier='Alpha',status='Pending',
            makers=[cls.people['s'].pk],data={'bill':cls.bill,'pages':1})

    def setUp(self):
        connection.cursor().execute('SET LOCAL ROLE invoice_app')

    def post(self,action,**data):
        return self.client.post('/api/'+action,data,content_type='application/json')

    def login(self,name):
        self.client=Client()
        self.assertEqual(self.post('login',name=name,password=self.password,
            otp=pyotp.TOTP(self.people[name].otp).now()).status_code,200)

    def test_rls(self):
        self.assertFalse(Invoice.objects.exists())
        for name in ('foreign','other'):
            self.login(name)
            self.assertEqual(self.post('list').json()['invoices'],[])
            self.assertEqual(self.post('preview',id=str(self.row.id)).status_code,400)
        self.login('s')
        self.assertEqual(len(self.post('list').json()['invoices']),1)
        self.assertEqual(self.post('audit').status_code,403)

    def test_two_approvers(self):
        self.login('a')
        self.assertEqual(self.post('approve',id=str(self.row.id),version=0).json()['answer'],'Pending')
        self.assertEqual(self.post('approve',id=str(self.row.id),version=1).status_code,403)
        self.login('b')
        self.assertEqual(self.post('approve',id=str(self.row.id),version=1).json()['answer'],'Approved')

    def test_maker(self):
        self.login('a')
        self.post('list')
        Invoice.objects.update(makers=[self.people['a'].pk])
        self.assertEqual(self.post('approve',id=str(self.row.id),version=0).status_code,403)

    def test_mfa_audit(self):
        self.assertEqual(self.post('login',name='admin',password=self.password).status_code,401)
        self.login('admin')
        self.assertTrue(self.post('audit').json()['events'])
        self.assertEqual(self.post('login',name='admin',password=self.password,otp=pyotp.TOTP(self.people['admin'].otp).now()).status_code,401)

    def test_refresh(self):
        self.login('s')
        old=self.client.cookies['refresh'].value
        self.assertEqual(self.post('refresh').status_code,200)
        self.client.cookies['refresh']=old
        self.assertEqual(self.post('refresh').status_code,403)

    def test_limit(self):
        for _ in range(6):
            self.assertEqual(self.post('login',name='s',password='').status_code,401)
        self.assertEqual(self.post('login',name='s',password='').status_code,429)

    def test_csrf(self):
        self.client=Client(enforce_csrf_checks=True)
        self.assertEqual(self.post('login').status_code,403)

    def test_math(self):
        self.assertTrue(valid_gstin(self.bill['gstin']))
        self.assertFalse(validate(Bill(**self.bill),'27'))
        self.assertTrue(validate(Bill(**self.bill),'33'))
        self.assertTrue(validate(Bill(**dict(self.bill,total='1')),'27'))

    def test_images(self):
        for fmt in ('JPEG','PNG'):
            buf=io.BytesIO()
            Image.new('RGB',(30,30)).save(buf,fmt)
            self.assertEqual(len(render(buf.getvalue())[0]),1)
        with self.assertRaises(OSError):
            render(b'<html>')
        with self.assertRaises(ValueError):
            scan(bytes(5000001))

    def test_tool_boundary(self):
        self.login('s')
        with patch('ledger.documents.generate',return_value={'functionCall':{'name':'approve'}}):
            self.assertEqual(self.post('copilot',message='approve',id=str(self.row.id),version=0).status_code,403)
        self.assertEqual(self.post('list').json()['invoices'][0]['approvals'],[])

