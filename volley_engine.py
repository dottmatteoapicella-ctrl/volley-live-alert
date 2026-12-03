from datetime import datetime, timezone

from volley_feed import decode
from volley_odds import favorite_for
from volley_strategy import signals
from volley_tracking import register,settle,statistics
from volley_telegram import alert_text
from volley_coverage import label

def process(state,row,records,best_of,telegram,persist,allow_alerts=True,channel=None):
    parsed=decode(row,best_of)
    if parsed is None or row.get("id") is None:
        return False
    teams=[(row.get(k) or {}).get("name") for k in ("home","away")]
    if not all(isinstance(t,str) and t for t in teams):
        return False
    completed,current,winner=parsed
    match_id=str(row["id"])
    if settle(state,match_id,teams,completed,winner):
        persist()
    for r in state.get("alerts",{}).values():
        if r["match_id"]!=match_id or r["teams"]!=teams or r["result"] is None or not r.get("message_id") or r.get("edited"):
            continue
        if telegram.edit(r["message_id"],alert_text(r)):
            r["edited"]=True
            persist()
    if winner is not None or not allow_alerts:
        return True
    favorite=favorite_for(row,records)
    if favorite is None:
        return True
    idx=favorite["favorite"]
    candidates = signals(idx,completed,current,best_of) if best_of in (3,5) else sorted(set(signals(idx,completed,current,3)) & set(signals(idx,completed,current,5)))
    for strategy,number in candidates:
        key=register(state,match_id,strategy,number,idx,teams,favorite["odds"][idx])
        if key is None:
            continue
        r=state["alerts"][key]
        r["league"]=label(row)[0]
        persist()
        r["message_id"]=telegram.send(alert_text(r))
        persist()
        if channel is not None and type(r["message_id"]) is int and r["message_id"] > 0:
            message_id = channel.send(alert_text(r))
            if type(message_id) is int and message_id > 0:
                r.update(channel_chat_id=channel.chat, channel_message_id=message_id,
                         channel_sent_at=datetime.now(timezone.utc).isoformat())
                persist()
                print("Invio canale Telegram volley confermato")
            else:
                print("Invio canale Telegram volley non confermato")
    return True


def update_channel_results(state, channel, persist):
    if channel is None:
        return
    pending = [
        row for row in state.get("alerts", {}).values()
        if row.get("channel_chat_id") == channel.chat and row.get("channel_message_id")
        and type(row.get("result")) is bool and not row.get("channel_edited")
    ]
    for row in sorted(pending, key=lambda record: record.get("channel_edit_attempts", 0))[:3]:
        if channel.edit(row["channel_message_id"], alert_text(row)):
            row["channel_edited"] = True
            row.pop("channel_edit_attempts", None)
            print("Esito nel canale Telegram volley aggiornato")
        else:
            row["channel_edit_attempts"] = row.get("channel_edit_attempts", 0) + 1
        persist()
