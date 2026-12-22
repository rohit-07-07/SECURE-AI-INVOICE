from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("ledger", "0005_vendor_attempts_vendor_challenge_vendor_contact_and_more")
    ]
    operations = [
        migrations.RunSQL(
            "GRANT UPDATE(attempts,challenge,sent_at) ON ledger_vendor TO invoice_app",
            "REVOKE UPDATE(attempts,challenge,sent_at) ON ledger_vendor FROM invoice_app",
        )
    ]
