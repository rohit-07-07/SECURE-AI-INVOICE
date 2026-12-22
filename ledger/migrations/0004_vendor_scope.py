from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("ledger", "0003_vendor")]
    operations = [migrations.RunSQL("""
    GRANT SELECT,UPDATE(destination,pending,verified,last_step) ON ledger_vendor TO invoice_app;
    ALTER TABLE ledger_vendor ENABLE ROW LEVEL SECURITY;
    ALTER TABLE ledger_vendor FORCE ROW LEVEL SECURITY;
    CREATE POLICY vendor_scope ON ledger_vendor USING (
      company=current_setting('app.company',true) AND
      (current_setting('app.role',true) IN ('clerk','admin','approver') OR
      (current_setting('app.role',true)='supplier' AND supplier=current_setting('app.supplier',true))));
    """)]
