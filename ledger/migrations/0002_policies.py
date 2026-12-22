from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("ledger", "0001_initial")]
    operations = [migrations.RunSQL("""
    GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO invoice_app;
    GRANT SELECT, UPDATE(last_step) ON ledger_account TO invoice_app;
    GRANT SELECT,INSERT,UPDATE,DELETE ON ledger_session,ledger_counter TO invoice_app;
    GRANT SELECT,INSERT,UPDATE ON ledger_invoice TO invoice_app;
    ALTER TABLE ledger_invoice ENABLE ROW LEVEL SECURITY;
    ALTER TABLE ledger_invoice FORCE ROW LEVEL SECURITY;
    CREATE POLICY scope ON ledger_invoice USING (
      company=current_setting('app.company',true)
      AND (current_setting('app.role',true) IN ('admin','clerk','approver')
           OR (current_setting('app.role',true)='supplier' AND supplier=current_setting('app.supplier',true)))
    );
    GRANT INSERT, SELECT ON ledger_event TO invoice_app;
    ALTER TABLE ledger_event ENABLE ROW LEVEL SECURITY;
    ALTER TABLE ledger_event FORCE ROW LEVEL SECURITY;
    CREATE POLICY record ON ledger_event FOR INSERT WITH CHECK (true);
    CREATE POLICY history ON ledger_event FOR SELECT USING (
      company=current_setting('app.company',true) AND current_setting('app.role',true)='admin'
    );
    """)]
