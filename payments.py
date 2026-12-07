import hashlib
import random
import xml.etree.ElementTree as ET

import aiohttp

from config import FREEDOM_API, FREEDOM_MERCHANT_ID, FREEDOM_SECRET


def enabled():
    return bool(FREEDOM_MERCHANT_ID and FREEDOM_SECRET)


def sign(script, params):
    values = [str(params[k]) for k in sorted(params)]
    return hashlib.md5(";".join([script, *values, FREEDOM_SECRET]).encode()).hexdigest()


async def call(script, params):
    params = {**params, "pg_merchant_id": FREEDOM_MERCHANT_ID, "pg_salt": str(random.randint(10**8, 10**9))}
    params["pg_sig"] = sign(script, params)
    async with aiohttp.ClientSession() as session:
        async with session.post(f"{FREEDOM_API}/{script}", data=params) as resp:
            text = await resp.text()
    return {el.tag: el.text for el in ET.fromstring(text)}


async def create_payment(order_id, amount, description):
    r = await call("init_payment.php", {"pg_order_id": order_id, "pg_amount": amount,
                                        "pg_description": description, "pg_testing_mode": 1})
    return r.get("pg_payment_id"), r.get("pg_redirect_url")


async def is_paid(payment_id):
    r = await call("get_status3.php", {"pg_payment_id": payment_id})
    return r.get("pg_payment_status") == "success"
