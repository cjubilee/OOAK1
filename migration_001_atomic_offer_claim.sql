-- ============================================
-- OOAK — Atomic Offer Claim Migration
-- ============================================
-- Fixes two race conditions:
--   1. Two sellers submitting at same time
--   2. Duplicate webhook delivery (Meta at-least-once)
-- ============================================

-- ---------------------------------------------------------------------------
-- 1) Atomic offer-claiming
--
-- Replaces "read → decide in Python → write" pattern with a single
-- transactional function. FOR UPDATE locks every broadcast row for this
-- request during the transaction, so two sellers submitting simultaneously
-- are serialized by Postgres itself.
-- ---------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION claim_active_offer(
    p_broadcast_id BIGINT,
    p_price NUMERIC,
    p_note TEXT,
    p_photo_url TEXT,
    p_expires_at TIMESTAMPTZ
) RETURNS TABLE (claimed BOOLEAN, rank INT) AS $$
DECLARE
    v_request_id BIGINT;
    v_already_active BOOLEAN;
    v_rank INT;
BEGIN
    SELECT request_id INTO v_request_id
    FROM request_broadcasts
    WHERE id = p_broadcast_id;

    IF v_request_id IS NULL THEN
        RETURN QUERY SELECT FALSE, NULL::INT;
        RETURN;
    END IF;

    -- Serializes concurrent claims for THIS request only
    PERFORM 1 FROM request_broadcasts
    WHERE request_id = v_request_id
    FOR UPDATE;

    SELECT EXISTS(
        SELECT 1 FROM request_broadcasts
        WHERE request_id = v_request_id AND status = 'active_offer'
    ) INTO v_already_active;

    SELECT COUNT(*) + 1 INTO v_rank
    FROM request_broadcasts
    WHERE request_id = v_request_id AND responded_at IS NOT NULL;

    UPDATE request_broadcasts
    SET price = p_price,
        response_note = p_note,
        photo_url = p_photo_url,
        offer_rank = v_rank,
        status = CASE WHEN v_already_active THEN 'pending' ELSE 'active_offer' END,
        responded_at = NOW(),
        expires_at = p_expires_at
    WHERE id = p_broadcast_id;

    RETURN QUERY SELECT (NOT v_already_active), v_rank;
END;
$$ LANGUAGE plpgsql;


-- ---------------------------------------------------------------------------
-- 2) Message idempotency at DB level
--
-- Without this, "check then insert" in app code has the same race as
-- offer-claiming did. Unique constraint makes INSERT itself the atomic check.
-- ---------------------------------------------------------------------------
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'processed_messages_message_id_key'
    ) THEN
        ALTER TABLE processed_messages
            ADD CONSTRAINT processed_messages_message_id_key
            UNIQUE (message_id);
    END IF;
END $$;