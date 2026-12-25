from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("ledger", "0008_level_three_security")]
    operations = [
        migrations.AddField(
            model_name="vendor",
            name="gstin",
            field=models.CharField(blank=True, max_length=15),
        ),
        migrations.AddField(
            model_name="vendor",
            name="aliases",
            field=models.JSONField(default=list),
        ),
        # The runtime role still has no INSERT on accounts. Enrolment goes through one
        # function that takes the company from the session scope, never from a parameter.
        migrations.RunSQL(
            """
    GRANT INSERT, UPDATE(gstin,aliases,orders) ON ledger_vendor TO invoice_app;
    CREATE POLICY vendor_enrol ON ledger_vendor AS RESTRICTIVE FOR INSERT WITH CHECK (
      company=current_setting('app.company',true) AND current_setting('app.role',true)='admin');
    CREATE FUNCTION public.folio_enrol(p_name text,p_password text,p_role text,p_supplier text,p_otp text)
    RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
    DECLARE tenant text := current_setting('app.company',true); region text;
    BEGIN
      IF coalesce(tenant,'')='' OR current_setting('app.role',true) IS DISTINCT FROM 'admin' THEN
        RAISE EXCEPTION 'Enrolment denied';
      END IF;
      IF p_role NOT IN ('supplier','clerk','approver','admin')
         OR (p_role='supplier')<>(p_supplier<>'')
         OR (p_role IN ('approver','admin') AND p_otp='') THEN
        RAISE EXCEPTION 'Invalid account';
      END IF;
      SELECT state INTO STRICT region FROM public.ledger_account WHERE company=tenant ORDER BY id LIMIT 1;
      INSERT INTO public.ledger_account(name,password,company,state,supplier,role,otp,last_step)
        VALUES(p_name,p_password,tenant,region,p_supplier,p_role,p_otp,0);
    END $$;
    REVOKE ALL ON FUNCTION public.folio_enrol(text,text,text,text,text) FROM PUBLIC;
    GRANT EXECUTE ON FUNCTION public.folio_enrol(text,text,text,text,text) TO invoice_app;
    """,
            reverse_sql="""
    DROP FUNCTION public.folio_enrol(text,text,text,text,text);
    DROP POLICY vendor_enrol ON ledger_vendor;
    REVOKE INSERT, UPDATE(gstin,aliases,orders) ON ledger_vendor FROM invoice_app;
    """,
        ),
    ]
