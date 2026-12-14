"""Opt-in CHIP payment staging. A browser redirect never authorizes a ZIP."""
from datetime import datetime, timezone
import json
import os
from urllib.error import HTTPError
from urllib.parse import urlencode
from uuid import UUID, uuid4

from flask import Blueprint, abort, jsonify, request
from web.rph_zip_chip import (
    Order, PaymentMismatch, checkout_for, checkout_target, confirmed_payment,
    create_payload, authenticated_callback, request_json, _uuid,
)
from web.transisi_zip_sales import BASE, buyer_gate, post_limit, _http
from web_v1_telegram_auth_routes import _config

PREFIX="/api/web/rph/zip-chip"
TABLE="rph_zip_chip_orders"
FIELDS="id,buyer_id,set_key,archive_sha,amount_sen,currency,status,provider_purchase_id,provider_brand_id,is_test"
ENV_ON="CIKGULAJU_RPH_ZIP_CHIP_ENABLED"
ENV_SALES="CIKGULAJU_RPH_ZIP_CHIP_CREATE_ENABLED"

class OrderConflict(Exception):
    pass

def _gateway_settings():
    mode=os.environ.get("CIKGULAJU_RPH_ZIP_CHIP_MODE","test")
    if mode not in ("test","live"):
        raise PaymentMismatch("Invalid gateway mode")
    return (
        _uuid(os.environ.get("CIKGULAJU_RPH_ZIP_CHIP_BRAND_ID","")),
        mode=="test",
        os.environ.get("CIKGULAJU_RPH_ZIP_CHIP_SECRET",""),
        os.environ.get("CIKGULAJU_RPH_ZIP_CHIP_PUBLIC_KEY","").replace("\\n","\n").encode(),
        os.environ.get("CIKGULAJU_RPH_ZIP_CHIP_METHOD","duitnow_qr")
    )

def _on():
    return os.environ.get(ENV_ON)=="1"

def _sales():
    return os.environ.get(ENV_SALES)=="1"

def _test_user(uid):
    return str(uid) in os.environ.get("CIKGULAJU_RPH_ZIP_CHIP_TEST_UIDS","").split(",")

def _rows(conf,method,where,body=None):
    try:
        raw=_http(conf,method,"/rest/v1/"+TABLE+"?"+urlencode(where),
                  payload=json.dumps(body,separators=(",",":")).encode() if body is not None else None,
                  headers={"Prefer":"return=representation"} if method!="GET" else None)
    except HTTPError as e:
        if e.code in (409,412):raise OrderConflict() from None
        raise PaymentMismatch("Order backend unavailable") from None
    try:
        result=json.loads(raw)
        if not isinstance(result,list) or any(not isinstance(x,dict) for x in result):raise ValueError()
        return result
    except (ValueError,TypeError) as e:
        raise PaymentMismatch("Unconfirmed order record") from e

def _latest(conf,uid,sku,is_test):
    rows=_rows(conf,"GET",{"select":FIELDS,"buyer_id":f"eq.{uid}","set_key":"eq."+sku,
                           "is_test":"eq."+str(is_test).lower(),"order":"created_at.desc","limit":"1"})
    return rows[0] if rows else None

def _order(conf,*,oid=None,uid=None,purchase_id=None):
    q={"select":FIELDS,"limit":"1"}
    if oid is not None:q["id"]="eq."+str(oid)
    if uid is not None:q["buyer_id"]=f"eq.{uid}"
    if purchase_id is not None:q["provider_purchase_id"]="eq."+purchase_id
    rows=_rows(conf,"GET",q)
    return rows[0] if rows else None

def _typed(row):
    if row.get("amount_sen")!=500 or row.get("currency")!="MYR":
        raise PaymentMismatch("Unexpected order price")
    return Order(row["id"],row["provider_brand_id"],row["is_test"],row.get("provider_purchase_id"))

def _state(row):
    return {"status":row["status"],"order_id":row["id"],"test":row["is_test"],"set_key":row["set_key"]}

def _change(conf,row,old,new,**extra):
    q={"id":"eq."+row["id"],"buyer_id":f"eq.{row['buyer_id']}",
       "status":"eq."+old,"select":FIELDS}
    values={"status":new,**extra}
    saved=_rows(conf,"PATCH",q,values)
    if len(saved)==1:return saved[0]
    another=_order(conf,oid=row["id"],uid=row["buyer_id"])
    if another and all(another.get(k)==v for k,v in values.items() if k!="paid_at"):return another
    raise OrderConflict()

def _reconcile(conf,row,gateway):
    order=_typed(row)
    brand,test,token,_,_=gateway
    if order.brand!=brand or order.is_test is not test:
        raise PaymentMismatch("Order belongs to a different gateway mode or brand")
    if order.purchase_id is None:
        return row
    payload=request_json(token,purchase_id=order.purchase_id)
    status=payload.get("status")
    if status in ("paid","cleared","settled"):
        confirmed_payment(order,payload)
        if row["status"]=="pending":
            return _change(conf,row,"pending","paid",paid_at=datetime.now(timezone.utc).isoformat())
        if row["status"]=="paid":
            return row
        raise PaymentMismatch("Unexpected terminal order state")
    from web.rph_zip_chip import _match
    _match(order,payload)
    if status in ("refunded","chargeback") and row["status"]=="paid":
        return _change(conf,row,"paid","refunded")
    if status in ("cancelled","expired") and row["status"]=="pending":
        return _change(conf,row,"pending","expired")
    if row["status"]=="paid":
        raise PaymentMismatch("Previously paid order not verified")
    return row

def make_chip_blueprint(packs, pack_ready, sign):
    bp=Blueprint("standalone_rph_zip_chip",__name__)
    def selection(v):
        if not hasattr(v,"get"):
            abort(400)
        s=tuple(v.get(k) for k in ("curriculum","year","subject"))
        if not all(isinstance(r,str) for r in s) or s not in packs:
            abort(404)
        return s
    def owner(oid):
        conf,uid,account=buyer_gate()
        row=_order(conf,oid=oid,uid=uid)
        if row is None:
            abort(404)
        return conf,uid,account,row

    @bp.errorhandler(PaymentMismatch)
    @bp.errorhandler(OrderConflict)
    @bp.errorhandler(OSError)
    def fail(_):
        return jsonify(error="Status bayaran belum disahkan. Sila semak semula sebelum buat bayaran lain."),503
    @bp.after_request
    def private(r):
        r.headers.update({"Cache-Control":"private, no-store","Vary":"Cookie",
                          "X-Content-Type-Options":"nosniff","Referrer-Policy":"no-referrer",
                          "X-Robots-Tag":"noindex, nofollow"})
        return r

    @bp.get(PREFIX)
    def status():
        key=selection(request.args)
        conf,uid,account=buyer_gate()
        if account.get("rakan_pembangun") is True:return jsonify(status="included")
        if not _on():return jsonify(status="closed")
        _,test,_,_,_=_gateway_settings()
        if test and not _test_user(uid):return jsonify(status="closed")
        previous=_latest(conf,uid,"/".join(key),test)
        if previous:return jsonify(_state(previous))
        return jsonify(status="available" if _sales() and pack_ready(conf,key) else "closed",test=test)

    @bp.post(PREFIX+"/order")
    def create():
        post_limit(1024)
        if not _on():abort(404)
        body=request.get_json(silent=True)
        key=selection(body)
        conf,uid,account=buyer_gate()
        if account.get("rakan_pembangun") is True:return jsonify(status="included")
        brand,test,token,_,method=_gateway_settings()
        if test and not _test_user(uid):abort(404)
        if not pack_ready(conf,key):abort(409)
        sku="/".join(key)
        row=_latest(conf,uid,sku,test)
        if row and row["status"]=="paid":return jsonify(_state(row))
        if row and row["status"]=="pending":
            order=_typed(row)
            response=request_json(token,purchase_id=order.purchase_id)
            from web.rph_zip_chip import _match
            _match(order,response)
            if response.get("status") in ("created","viewed","error","overdue"):
                return jsonify(_state(row)|{"checkout_url":checkout_target(response.get("checkout_url"),order.purchase_id)})
            return jsonify(_state(_reconcile(conf,row,_gateway_settings())))
        if row and row["status"]=="creating":
            # After an uncertain POST do not create a duplicate purchase.
            return jsonify(_state(row)),202
        if not _sales():
            abort(404)
        oid=str(uuid4())
        order=Order(oid,brand,test)
        payload=create_payload(order,body.get("email"),BASE,method)
        row,=_rows(conf,"POST",{"select":FIELDS},{
            "id":oid,"buyer_id":uid,"set_key":sku,"archive_sha":packs[key][4],
            "amount_sen":500,"currency":"MYR","provider_brand_id":brand,"is_test":test})
        reply=request_json(token,payload=payload)
        pid,url=checkout_for(order,reply)
        row=_change(conf,row,"creating","pending",provider_purchase_id=pid)
        return jsonify(_state(row)|{"checkout_url":url})

    @bp.post(PREFIX+"/callback")
    def callback():
        if not _on():abort(404)
        if request.content_length is None or not 0<request.content_length<=65536:abort(413)
        brand,test,token,pub,_=_gateway_settings()
        try:
            remote=authenticated_callback(request.get_data(cache=False),request.headers.get("X-Signature",""),pub)
        except PaymentMismatch:
            abort(403)
        pid=_uuid(remote.get("id"))
        conf=_config()
        row=_order(conf,purchase_id=pid)
        if row is None:
            # Create/associate race: return retryable, not success.
            return "",503
        order=_typed(row)
        if order.brand!=brand or order.is_test is not test:abort(409)
        confirmed_payment(order,remote)
        row=_reconcile(conf,row,_gateway_settings())
        return ("",204) if row["status"]=="paid" else ("",409)

    @bp.post(PREFIX+"/<uuid:oid>/refresh")
    def refresh(oid):
        post_limit(256)
        if not _on():abort(404)
        conf,uid,_,row=owner(oid)
        if row["is_test"] and not _test_user(uid):abort(404)
        return jsonify(_state(_reconcile(conf,row,_gateway_settings())))

    @bp.post(PREFIX+"/<uuid:oid>/download")
    def download(oid):
        post_limit(256)
        if not _on():abort(404)
        conf,_,_,row=owner(oid)
        if row["is_test"] or row["status"]!="paid":abort(403)
        row=_reconcile(conf,row,_gateway_settings())
        if row["status"]!="paid":abort(403)
        key=tuple(row["set_key"].split("/"))
        if key not in packs or not pack_ready(conf,key):abort(503)
        path,filename,count,_,checksum=packs[key]
        return jsonify(url=sign(conf,path,filename),word_count=count,sha256=checksum)
    return bp
