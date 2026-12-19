"""Basic interpretable risk signals used alongside model predictions."""
def explain_signals(tx: dict) -> list[str]:
    reasons = []
    amount = float(tx.get("transaction_amount", 0) or 0)
    if amount >= 20_000: reasons.append("Transaction amount is unusually high")
    if tx.get("is_new_device"): reasons.append("Transaction is from a new device")
    if tx.get("is_new_location"): reasons.append("Transaction is from an unusual location")
    if int(tx.get("previous_failed_count", 0) or 0) >= 3: reasons.append("Multiple previous payment failures")
    if float(tx.get("failure_ratio", 0) or 0) >= .25: reasons.append("High historical payment failure ratio")
    if int(tx.get("transactions_in_last_10_minutes", 0) or 0) >= 3: reasons.append("Unusually high transaction velocity in the last ten minutes")
    if float(tx.get("amount_deviation_ratio", 1) or 1) >= 5: reasons.append("Amount is far above the account's typical transaction size")
    if int(tx.get("device_account_count", 1) or 1) >= 4: reasons.append("Device is associated with multiple accounts")
    if float(tx.get("ip_risk_score", 0) or 0) >= .65: reasons.append("Elevated IP risk score")
    if tx.get("is_international"): reasons.append("International transaction")
    hour = int(tx.get("transaction_hour", 12) or 0)
    if hour < 5: reasons.append("Transaction occurred during unusual late-night hours")
    return reasons
