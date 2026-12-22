import io,secrets,pyotp
from unittest.mock import patch
from django.db import connection
from django.test import TestCase,Client
from django.contrib.auth.hashers import make_password
from PIL import Image
from .models import Account, Invoice, Vendor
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
        cls.vendor=Vendor.objects.create(company='One',supplier='Alpha',city='Mumbai',verifier=pyotp.random_base32(),
            orders={'PO':[dict(description='Steel',ordered='2',received='2',price='50000',receipt='GR')]})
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


    def test_fraud(self):
        from .operations import fraud
        self.login('s')
        self.post('list')
        self.row.data['hash']='f'*16
        self.row.status='Approved'
        self.row.save()
        other=Invoice.objects.create(company='One',supplier='Alpha',data=self.row.data)
        evidence=str(fraud(other))
        for key in ('image distance','same number','same total'):
            self.assertIn(key,evidence)
        other.data['bill']['lines'][0]['price']='80000'
        self.assertIn('historical',str(fraud(other)))

    def test_matching(self):
        self.login('c')
        self.assertEqual(self.post('match',id=str(self.row.pk),version=0,order='PO').json()['answer'],'Pending')
        self.row.data['bill']['lines'][0]['price']='90000'
        self.row.save(update_fields=['data'])
        self.assertEqual(self.post('match',id=str(self.row.pk),version=1,order='PO').json()['answer'],'Review')
        self.row.refresh_from_db()
        self.assertIn('expected 50000',str(self.row.issues))

    def test_bank(self):
        from django.utils.timezone import now
        from datetime import timedelta
        self.login('s')
        self.assertEqual(self.post('bank',operation='request',supplier='Alpha',destination='SIM-RESERVE').status_code,200)
        self.assertEqual(self.post('bank',operation='verify',supplier='Alpha',otp='').status_code,403)
        self.login('admin')
        self.assertEqual(self.post('bank',operation='verify',supplier='Alpha',otp=pyotp.TOTP(self.vendor.verifier).now()).status_code,200)
        self.assertEqual(self.post('bank',operation='release',supplier='Alpha').status_code,403)
        Vendor.objects.update(verified=now()-timedelta(hours=49))
        self.assertEqual(self.post('bank',operation='release',supplier='Alpha').status_code,200)

    def test_payment(self):
        from django.utils.timezone import localdate
        self.login('a')
        self.post('list')
        Invoice.objects.update(status='Approved',approvals=[self.people['a'].pk,self.people['b'].pk])
        with patch('ledger.documents.choose',return_value=('prepare_batch',{'day':str(localdate())})):
            token=self.post('copilot',message='prepare').json()['token']
        code=pyotp.TOTP(self.people['a'].otp).now()
        self.assertEqual(self.post('pay',token=token,otp=code).status_code,403)
        Account.objects.filter(name='a').update(last_step=0)
        self.assertEqual(self.post('pay',token=token+'x',otp=code).status_code,403)
        self.assertIn('SIM-PRIMARY',self.post('pay',token=token,otp=code).json()['csv'])
        Account.objects.filter(name='a').update(last_step=0)
        self.assertEqual(self.post('pay',token=token,otp=code).status_code,403)

    def test_filters(self):
        self.login('c')
        with patch('ledger.documents.choose',return_value=('filter_invoices',{'minimum':50000,'city':'Mumbai','unpaid':True})):
            self.assertEqual(self.post('copilot',message='filter').json()['ids'],[str(self.row.id)])
        self.login('s')
        with patch('ledger.documents.choose',return_value=('prepare_batch',{})):
            self.assertEqual(self.post('copilot',message='prepare').status_code,403)

