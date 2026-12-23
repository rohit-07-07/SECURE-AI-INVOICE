from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("ledger", "0007_level_three")]
    operations = [
        migrations.RunSQL(
            """
    GRANT USAGE ON SEQUENCE ledger_chainentry_id_seq, ledger_delivery_id_seq, ledger_paymentreceipt_id_seq TO invoice_app;
    GRANT SELECT,INSERT ON ledger_chainentry,ledger_paymentreceipt,ledger_delivery TO invoice_app;
    GRANT SELECT ON ledger_chainhead TO invoice_app;
    ALTER TABLE ledger_chainentry ENABLE ROW LEVEL SECURITY;
    ALTER TABLE ledger_chainentry FORCE ROW LEVEL SECURITY;
    ALTER TABLE ledger_chainhead ENABLE ROW LEVEL SECURITY;
    ALTER TABLE ledger_paymentreceipt ENABLE ROW LEVEL SECURITY;
    ALTER TABLE ledger_paymentreceipt FORCE ROW LEVEL SECURITY;
    ALTER TABLE ledger_delivery ENABLE ROW LEVEL SECURITY;
    ALTER TABLE ledger_delivery FORCE ROW LEVEL SECURITY;
    CREATE POLICY journal ON ledger_chainentry USING (
      company=current_setting('app.company',true) AND current_setting('app.role',true) IN ('approver','supplier','admin') AND (current_setting('app.role',true)<>'supplier' OR event->>'target'=current_setting('app.supplier',true)));
    CREATE POLICY anchor ON ledger_chainhead FOR SELECT USING (
      company=current_setting('app.company',true) AND current_setting('app.role',true) IN ('approver','supplier','admin'));
    CREATE POLICY receipt ON ledger_paymentreceipt USING (
      company=current_setting('app.company',true) AND current_setting('app.role',true)='approver'
      AND actor::text=current_setting('app.actor',true));
    CREATE POLICY mail ON ledger_delivery USING (
      company=current_setting('app.company',true) AND current_setting('app.role',true) IN ('admin','clerk'));
    CREATE FUNCTION public.folio_anchor() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER
    SET search_path=pg_catalog AS $$
    BEGIN
      INSERT INTO public.ledger_chainhead(company,position,signature)
        VALUES(NEW.company,0,repeat('0',64)) ON CONFLICT DO NOTHING;
      UPDATE public.ledger_chainhead SET position=NEW.position, signature=NEW.signature
        WHERE company=NEW.company AND position=NEW.position-1 AND signature=NEW.previous;
      IF NOT FOUND THEN RAISE EXCEPTION 'Journal continuity violation'; END IF;
      RETURN NEW;
    END $$;
    REVOKE ALL ON FUNCTION public.folio_anchor() FROM PUBLIC;
    CREATE TRIGGER folio_journal AFTER INSERT ON ledger_chainentry
      FOR EACH ROW EXECUTE FUNCTION public.folio_anchor();
    """,
            reverse_sql="""
    DROP TRIGGER folio_journal ON ledger_chainentry;
    DROP FUNCTION public.folio_anchor();
    DROP POLICY journal ON ledger_chainentry;
    DROP POLICY anchor ON ledger_chainhead;
    DROP POLICY receipt ON ledger_paymentreceipt;
    DROP POLICY mail ON ledger_delivery;
    """,
        )
    ]
