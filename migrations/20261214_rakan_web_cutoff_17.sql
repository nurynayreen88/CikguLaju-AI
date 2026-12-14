-- Move the authorized Web cutoff to 17 Dec 00:00 MYT. No member, payment or ZIP rows change.
CREATE OR REPLACE FUNCTION public.review_rakan_payment(p_payment_id bigint, p_payer bigint, p_admin bigint, p_proof_received_at timestamp with time zone, p_decision text)
 RETURNS jsonb
 LANGUAGE plpgsql
 SET search_path TO ''
AS $function$
DECLARE
    payment public.bot_payment_requests%ROWTYPE;
    existing public.pioneer_entitlements%ROWTYPE;
    reference text;
    approved jsonb;
    reward jsonb;
BEGIN
    IF p_payment_id IS NULL OR p_payment_id <= 0 OR p_payer IS NULL OR p_payer <= 0
       OR p_admin IS NULL OR p_admin <= 0
       OR p_decision IS NULL OR p_decision NOT IN ('approved', 'rejected') THEN
        RETURN jsonb_build_object('error', 'invalid');
    END IF;

    SELECT * INTO payment FROM public.bot_payment_requests
    WHERE id = p_payment_id AND chat_id = p_payer::text FOR UPDATE;
    IF NOT FOUND THEN
        RETURN jsonb_build_object('error', 'missing');
    END IF;
    IF payment.status <> 'pending' THEN
        RETURN jsonb_build_object('error', 'reviewed');
    END IF;
    IF payment.amount NOT IN (10.00, 20.00) AND NOT (
        payment.amount = 30.00
        AND payment.proof_received_at >= TIMESTAMPTZ '2026-12-16 16:00:00+00'
        AND payment.notes IS NOT DISTINCT FROM 'proof_received_web_private'
        AND payment.proof_web_path IS NOT NULL
        AND payment.proof_web_sha256 IS NOT NULL
        AND EXISTS (SELECT 1 FROM storage.objects o WHERE
          o.bucket_id='cikgulaju-payment-receipts' AND o.name=payment.proof_web_path)
    ) THEN
        RETURN jsonb_build_object('error', 'unsupported');
    END IF;
    IF payment.proof_received_at IS NULL
       OR payment.proof_received_at IS DISTINCT FROM p_proof_received_at
       OR NOT (
          nullif(btrim(payment.proof_telegram_file_id), '') IS NOT NULL
          OR (
             payment.proof_web_path IS NOT NULL
             AND payment.proof_web_sha256 IS NOT NULL
             AND EXISTS (
               SELECT 1 FROM storage.objects o
               WHERE o.bucket_id='cikgulaju-payment-receipts'
                 AND o.name=payment.proof_web_path
             )
          )
       ) THEN
        RETURN jsonb_build_object('error', 'proof_changed');
    END IF;

    IF p_decision = 'approved' THEN
        PERFORM pg_advisory_xact_lock(20261026, 500);
        SELECT * INTO existing FROM public.pioneer_entitlements
        WHERE telegram_user_id = p_payer FOR UPDATE;
        IF FOUND AND existing.revoked_at IS NULL THEN
            RETURN jsonb_build_object('error', 'already_active');
        END IF;

        reference := 'rakan-payment:' || p_payment_id::text;
        IF existing.revoked_at IS NOT NULL THEN
            approved := public.reactivate_pioneer_after_revocation(
                p_payer, reference, p_admin, p_payment_id);
        ELSE
            approved := public.approve_pioneer_early_bird(p_payer, reference, p_admin);
        END IF;
        IF approved->>'approved' IS DISTINCT FROM 'true' THEN
            RAISE EXCEPTION 'Rakan payment approval was not confirmed';
        END IF;
    END IF;

    UPDATE public.bot_payment_requests
    SET status = p_decision, reviewed_at = now(), reviewed_by = p_admin::text,
        notes = CASE WHEN p_decision = 'approved'
            THEN 'Rakan Pembangun verified by admin' ELSE 'Rakan Pembangun rejected by admin' END
    WHERE id = p_payment_id;

    IF p_decision = 'approved' THEN
        reward := public.referral_award_verified_payment(p_payer, 'pioneer', reference);
    END IF;
    RETURN jsonb_build_object('status', p_decision, 'reward', reward);
END;
$function$;

CREATE OR REPLACE FUNCTION public.referral_award_verified_payment(p_payer_user_id bigint, p_payment_kind text, p_payment_reference text)
 RETURNS jsonb
 LANGUAGE plpgsql
 SET search_path TO ''
AS $function$
DECLARE v_referrer bigint;
DECLARE v_capture timestamptz;
DECLARE v_amount numeric(12,2);
DECLARE v_percent numeric(5,2);
DECLARE v_points numeric(12,2);
DECLARE v_added bigint;
BEGIN
    IF p_payer_user_id IS NULL OR p_payer_user_id <= 0
       OR p_payment_kind NOT IN ('pioneer','subscription')
       OR nullif(btrim(p_payment_reference),'') IS NULL THEN
        RETURN jsonb_build_object('awarded',false,'reason','invalid');
    END IF;
    SELECT s.referrer_user_id,s.captured_at
      INTO v_referrer,v_capture
      FROM public.referral_signups s
      JOIN public.referral_members m
        ON m.referrer_user_id=s.referrer_user_id
     WHERE s.referred_user_id=p_payer_user_id
       AND m.enabled IS TRUE;
    IF v_referrer IS NULL THEN
        RETURN jsonb_build_object('awarded',false,'reason','no_referral');
    END IF;

    IF p_payment_kind='pioneer' THEN
        IF NOT EXISTS (
            SELECT 1 FROM public.pioneer_entitlements
            WHERE telegram_user_id=p_payer_user_id
              AND payment_reference=p_payment_reference
              AND entitlement='PIONEER_LIFETIME'
              AND approved_by > 0 AND revoked_at IS NULL
              AND approved_at >= v_capture
        ) THEN
            RETURN jsonb_build_object('awarded',false,'reason','not_verified');
        END IF;
        -- Read the amount from an actual approved Supabase payment, not the uploaded receipt.
        -- Match the entitlement approval to its own bank-verified review; fail closed if missing.
        SELECT p.amount INTO v_amount
          FROM public.pioneer_entitlements e
          JOIN public.bot_payment_requests p
            ON p.chat_id=e.telegram_user_id::text
           AND p.status='approved'
           AND p.reviewed_at IS NOT NULL
           AND (p.amount IN (10.00,20.00) OR (
              p.amount=30.00 AND p.proof_web_path IS NOT NULL
              AND p.proof_received_at >= TIMESTAMPTZ '2026-12-16 16:00:00+00'
              AND p.notes='Rakan Pembangun verified by admin'
              AND p_payment_reference='rakan-payment:' || p.id::text))
           AND abs(extract(epoch from (p.reviewed_at-e.approved_at))) <= 300
         WHERE e.telegram_user_id=p_payer_user_id
           AND e.payment_reference=p_payment_reference
           AND e.revoked_at IS NULL
         ORDER BY abs(extract(epoch from (p.reviewed_at-e.approved_at))) ASC
         LIMIT 1;
        IF v_amount IS NULL THEN
            RETURN jsonb_build_object('awarded',false,'reason','payment_amount_unverified');
        END IF;
    ELSE
        SELECT amount_rm INTO v_amount
          FROM public.subscription_payments
         WHERE telegram_user_id=p_payer_user_id
           AND payment_reference=p_payment_reference
           AND status IN ('paid','approved')
           AND amount_rm > 0
           AND created_at >= v_capture
         LIMIT 1;
        IF v_amount IS NULL THEN
            RETURN jsonb_build_object('awarded',false,'reason','not_verified');
        END IF;
    END IF;

    SELECT reward_percent INTO v_percent
      FROM public.referral_reward_settings
     WHERE id = 1 AND enabled IS TRUE;
    IF v_percent IS NULL THEN
        RETURN jsonb_build_object('awarded',false,'reason','reward_disabled');
    END IF;
    -- Exact decimal arithmetic, rounded to two decimal point units.
    v_points := round(v_amount * v_percent / 100, 2);
    IF v_points <= 0 THEN
        RETURN jsonb_build_object('awarded',false,'reason','amount_too_small');
    END IF;
    INSERT INTO public.referral_point_events (
        referrer_user_id,referred_user_id,payment_kind,
        payment_reference,points_delta
    ) VALUES (
        v_referrer,p_payer_user_id,p_payment_kind,
        p_payment_reference,v_points
    ) ON CONFLICT DO NOTHING RETURNING id INTO v_added;
    RETURN jsonb_build_object(
        'awarded',v_added IS NOT NULL,
        'points',CASE WHEN v_added IS NULL THEN 0 ELSE v_points END,
        'reason',CASE WHEN v_added IS NULL THEN 'already_awarded' ELSE 'ok' END
    );
END;
$function$;

CREATE OR REPLACE FUNCTION public.reactivate_pioneer_after_revocation(p_telegram_user_id bigint, p_payment_reference text, p_approved_by bigint, p_payment_request_id bigint)
 RETURNS jsonb
 LANGUAGE plpgsql
 SET search_path TO ''
AS $function$
declare
  v_previous public.pioneer_entitlements%rowtype;
  v_reference text;
  v_active_count integer;
begin
  if p_telegram_user_id is null or p_telegram_user_id <= 0
      or p_approved_by is null or p_approved_by <= 0
      or p_payment_request_id is null or p_payment_request_id <= 0
      or nullif(btrim(p_payment_reference),'') is null then
    raise exception 'Invalid pioneer reactivation parameters';
  end if;
  v_reference := btrim(p_payment_reference);
  if length(v_reference) > 220 then
    raise exception 'Payment reference too long';
  end if;

  -- Lock consistently with the existing first-time approval RPC.
  perform pg_catalog.pg_advisory_xact_lock(20261026, 500);
  select * into v_previous
    from public.pioneer_entitlements
   where telegram_user_id = p_telegram_user_id
   for update;
  if not found or v_previous.revoked_at is null then
    raise exception 'Revoked pioneer entitlement required';
  end if;

  -- Bot manually verifies the actual bank transaction before invoking.
  -- DB independently requires a Pending, owner-matched, valid recorded proof.
  if not exists (
    select 1 from public.bot_payment_requests p
     where p.id = p_payment_request_id
       and p.chat_id = p_telegram_user_id::text
       and p.status = 'pending'
       and p.proof_received_at is not null
       and (
          (p.amount in (10.00,20.00)
            and nullif(btrim(p.proof_telegram_file_id),'') is not null
            and p.notes in ('proof_received_web','proof_received_admin_notified'))
          or (
            (p.amount=20.00 OR
              (p.amount=30.00 AND p.proof_received_at >= TIMESTAMPTZ '2026-12-16 16:00:00+00'))
            AND p.notes in ('proof_received_web_private','proof_received_web_private_rm20_before_switch')
            AND p.proof_web_path IS NOT NULL AND p.proof_web_sha256 IS NOT NULL
            AND EXISTS (SELECT 1 FROM storage.objects o WHERE
              o.bucket_id='cikgulaju-payment-receipts' AND o.name=p.proof_web_path)
          )
       )
  ) then
    raise exception 'Matching pending verified proof required';
  end if;

  -- Neither the original nor a previous reactivation reference may be reused.
  if exists(select 1 from public.pioneer_entitlements
             where payment_reference = v_reference)
     or exists(select 1 from public.pioneer_entitlement_reactivations
                where previous_payment_reference = v_reference
                   or new_payment_reference = v_reference) then
    raise exception 'Payment reference already used';
  end if;

  select public.pioneer_early_bird_count() into v_active_count;
  if v_active_count >= 1000 then
    raise exception 'Pioneer quota full';
  end if;

  insert into public.pioneer_entitlement_reactivations (
    payment_request_id, telegram_user_id,
    previous_payment_reference, previous_approved_by,
    previous_approved_at, previous_revoked_by, previous_revoked_at,
    new_payment_reference, reactivated_by
  ) values (
    p_payment_request_id, p_telegram_user_id,
    v_previous.payment_reference, v_previous.approved_by,
    v_previous.approved_at, v_previous.revoked_by, v_previous.revoked_at,
    v_reference, p_approved_by
  );
  update public.pioneer_entitlements
     set payment_reference = v_reference,
         approved_by = p_approved_by,
         approved_at = now(),
         revoked_at = null,
         revoked_by = null
   where telegram_user_id = p_telegram_user_id
     and revoked_at = v_previous.revoked_at;
  if not found then
    raise exception 'Concurrent entitlement change';
  end if;
  return pg_catalog.jsonb_build_object(
      'approved', true, 'reactivated', true,
      'count', v_active_count + 1, 'remaining', 999 - v_active_count);
end;
$function$;
