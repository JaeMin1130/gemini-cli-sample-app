# -*- coding: utf-8 -*-
"""
KIS API Authentication Module - Shared across integrated trading app
Updated for modular structure
"""

import asyncio
import copy
import json
import logging
import os
import time
from base64 import b64decode
from collections import namedtuple
from collections.abc import Callable
from datetime import datetime
from io import StringIO

import pandas as pd
import requests
import websockets
import yaml
from Crypto.Cipher import AES
from Crypto.Util.Padding import unpad

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

clearConsole = lambda: os.system("cls" if os.name in ("nt", "dos") else "clear")

key_bytes = 32

# 설정 경로 (프로젝트 루트에 config/kis_devlp.yaml 필요)
config_root = os.path.join(os.path.dirname(os.path.dirname(__file__)), "config")

# config 파일이 없으면 생성 안내
if not os.path.exists(config_root):
    os.makedirs(config_root)
    logger.warning(f"⚠ Config directory created at {config_root}")

config_file = os.path.join(config_root, "kis_devlp.yaml")
if not os.path.exists(config_file):
    logger.error(f"❌ Config file not found: {config_file}")
    logger.error("📝 Please create 'config/kis_devlp.yaml' with your KIS API credentials")
    raise FileNotFoundError(f"Config file not found at {config_file}")

token_tmp = os.path.join(config_root, f"KIS{datetime.today().strftime('%Y%m%d')}")

# 토큰 파일 생성
if not os.path.exists(token_tmp):
    open(token_tmp, "w+").close()

# 설정 파일 로드
with open(config_file, encoding="UTF-8") as f:
    _cfg = yaml.load(f, Loader=yaml.FullLoader)

_TRENV = tuple()
_last_auth_time = datetime.now()
_autoReAuth = False
_DEBUG = False
_isPaper = False
_smartSleep = 0.1

# 기본 헤더값
_base_headers = {
    "Content-Type": "application/json",
    "Accept": "text/plain",
    "charset": "UTF-8",
    "User-Agent": _cfg.get("my_agent", "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"),
}

def save_token(my_token, my_expired):
    """토큰 저장"""
    valid_date = datetime.strptime(my_expired, "%Y-%m-%d %H:%M:%S")
    with open(token_tmp, "w", encoding="utf-8") as f:
        f.write(f"token: {my_token}\n")
        f.write(f"valid-date: {valid_date}\n")

def read_token():
    """저장된 토큰 확인"""
    try:
        with open(token_tmp, encoding="UTF-8") as f:
            tkg_tmp = yaml.load(f, Loader=yaml.FullLoader)
        
        if not tkg_tmp:
            return None
            
        exp_dt = datetime.strftime(tkg_tmp["valid-date"], "%Y-%m-%d %H:%M:%S")
        now_dt = datetime.today().strftime("%Y-%m-%d %H:%M:%S")
        
        if exp_dt > now_dt:
            return tkg_tmp["token"]
        else:
            return None
    except Exception:
        return None

def _getBaseHeader():
    """기본 헤더 반환"""
    if _autoReAuth:
        reAuth()
    return copy.deepcopy(_base_headers)

def _setTRENV(cfg):
    """거래 환경 설정"""
    nt1 = namedtuple(
        "KISEnv",
        ["my_app", "my_sec", "my_acct", "my_prod", "my_htsid", "my_token", "my_url", "my_url_ws"],
    )
    d = {
        "my_app": cfg["my_app"],
        "my_sec": cfg["my_sec"],
        "my_acct": cfg["my_acct"],
        "my_prod": cfg["my_prod"],
        "my_htsid": cfg["my_htsid"],
        "my_token": cfg["my_token"],
        "my_url": cfg["my_url"],
        "my_url_ws": cfg["my_url_ws"],
    }
    
    global _TRENV
    _TRENV = nt1(**d)

def isPaperTrading():
    """모의투자 여부 확인"""
    return _isPaper

def changeTREnv(token_key, svr="prod", product=None):
    """거래 환경 변경"""
    if product is None:
        product = _cfg.get("my_prod", "01")
        
    cfg = dict()
    global _isPaper
    
    if svr == "prod":
        ak1 = "my_app"
        ak2 = "my_sec"
        _isPaper = False
        _smartSleep = 0.05
    elif svr == "vps":
        ak1 = "paper_app"
        ak2 = "paper_sec"
        _isPaper = True
        _smartSleep = 0.5

    cfg["my_app"] = _cfg.get(ak1)
    cfg["my_sec"] = _cfg.get(ak2)

    # 계좌번호 설정
    if svr == "prod" and product == "01":
        cfg["my_acct"] = _cfg.get("my_acct_stock", "")
    elif svr == "vps" and product == "01":
        cfg["my_acct"] = _cfg.get("my_paper_stock", "")
    else:
        cfg["my_acct"] = _cfg.get(f"my_acct_{product}", _cfg.get("my_acct_stock", ""))

    cfg["my_prod"] = product
    cfg["my_htsid"] = _cfg.get("my_htsid", "")
    cfg["my_url"] = _cfg.get(svr, "")

    try:
        my_token = _TRENV.my_token
    except AttributeError:
        my_token = ""
        
    cfg["my_token"] = my_token if token_key else token_key
    cfg["my_url_ws"] = _cfg.get("ops" if svr == "prod" else "vops", "")

    _setTRENV(cfg)

def _getResultObject(json_data):
    """JSON 응답을 객체로 변환"""
    _tc_ = namedtuple("res", json_data.keys())
    return _tc_(**json_data)

def auth(svr="prod", product=None, url=None):
    """KIS API 인증"""
    if product is None:
        product = _cfg.get("my_prod", "01")
        
    p = {"grant_type": "client_credentials"}
    
    if svr == "prod":
        ak1 = "my_app"
        ak2 = "my_sec"
    elif svr == "vps":
        ak1 = "paper_app"
        ak2 = "paper_sec"

    p["appkey"] = _cfg.get(ak1)
    p["appsecret"] = _cfg.get(ak2)

    saved_token = read_token()
    if saved_token is None:
        url = f"{_cfg.get(svr)}/oauth2/tokenP"
        try:
            res = requests.post(url, data=json.dumps(p), headers=_getBaseHeader())
            rescode = res.status_code
            if rescode == 200:
                my_token = _getResultObject(res.json()).access_token
                my_expired = _getResultObject(res.json()).access_token_token_expired
                save_token(my_token, my_expired)
                logger.info("✓ New authentication token acquired")
            else:
                logger.error(f"❌ Authentication failed: {rescode}")
                raise Exception("Authentication failed")
        except Exception as e:
            logger.error(f"❌ Authentication error: {e}")
            raise
    else:
        my_token = saved_token
        logger.info("✓ Using existing authentication token")

    changeTREnv(my_token, svr, product)
    _base_headers["authorization"] = f"Bearer {my_token}"
    _base_headers["appkey"] = _TRENV.my_app
    _base_headers["appsecret"] = _TRENV.my_sec

    global _last_auth_time
    _last_auth_time = datetime.now()

def reAuth(svr="prod", product=None):
    """토큰 재발급"""
    if product is None:
        product = _cfg.get("my_prod", "01")
        
    n2 = datetime.now()
    if (n2 - _last_auth_time).seconds >= 86400:
        auth(svr, product)

def getEnv():
    """설정 반환"""
    return _cfg

def smart_sleep():
    """API 요청 레이트 제한"""
    time.sleep(_smartSleep)

def getTREnv():
    """거래 환경 반환"""
    return _TRENV

def set_order_hash_key(h, p):
    """주문 해시 키 설정"""
    url = f"{getTREnv().my_url}/uapi/hashkey"
    res = requests.post(url, data=json.dumps(p), headers=h)
    rescode = res.status_code
    if rescode == 200:
        h["hashkey"] = _getResultObject(res.json()).HASH
    else:
        logger.error(f"Error setting hash key: {rescode}")

class APIResp:
    """API 응답 처리"""
    def __init__(self, resp):
        self._rescode = resp.status_code
        self._resp = resp
        self._header = self._setHeader()
        self._body = self._setBody()
        self._err_code = self._body.msg_cd
        self._err_message = self._body.msg1

    def getResCode(self):
        return self._rescode

    def _setHeader(self):
        fld = dict()
        for x in self._resp.headers.keys():
            if x.islower():
                fld[x] = self._resp.headers.get(x)
        _th_ = namedtuple("header", fld.keys())
        return _th_(**fld)

    def _setBody(self):
        _tb_ = namedtuple("body", self._resp.json().keys())
        return _tb_(**self._resp.json())

    def getHeader(self):
        return self._header

    def getBody(self):
        return self._body

    def getResponse(self):
        return self._resp

    def isOK(self):
        try:
            if self.getBody().rt_cd == "0":
                return True
            else:
                return False
        except:
            return False

    def getErrorCode(self):
        return self._err_code

    def getErrorMessage(self):
        return self._err_message

def _url_fetch(api_url, ptr_id, tr_cont, params, appendHeaders=None, postFlag=False):
    """API 요청 공통 함수"""
    url = f"{getTREnv().my_url}{api_url}"
    headers = _getBaseHeader()

    tr_id = ptr_id
    if ptr_id[0] in ("T", "J", "C"):
        if isPaperTrading():
            tr_id = "V" + ptr_id[1:]

    headers["tr_id"] = tr_id
    headers["custtype"] = "P"
    headers["tr_cont"] = tr_cont

    if appendHeaders is not None:
        if len(appendHeaders) > 0:
            for x in appendHeaders.keys():
                headers[x] = appendHeaders.get(x)

    try:
        if postFlag:
            res = requests.post(url, headers=headers, data=json.dumps(params))
        else:
            res = requests.get(url, headers=headers, params=params)

        if res.status_code == 200:
            return APIResp(res)
        else:
            logger.error(f"API Error: {res.status_code} - {res.text}")
            raise Exception(f"API Error: {res.status_code}")
    except Exception as e:
        logger.error(f"Request failed: {e}")
        raise
