# @arabizer-part indent=0
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
معرّب الألعاب - Game Arabizer
أداة متعددة المنصات (ويندوز / ماك / لينكس) لتعريب نصوص الألعاب:
  * استخراج النصوص من ملفات المحركات المعروفة
  * ترجمة آلية (Google مجاناً، Claude، أو أي خدمة متوافقة مع OpenAI مثل Ollama / DeepSeek)
  * إصلاح ظهور العربية (ربط الحروف + الاتجاه من اليمين لليسار) للمحركات التي لا تدعمها
  * حماية المتغيرات والوسوم مثل {0} و %s و <color> و \\C[2] و [name]

لا يحتاج أي مكتبات خارجية — Python 3.8+ فقط.
تشغيل الواجهة:   python3 arabizer.py
سطر الأوامر:     python3 arabizer.py run <ملفات/مجلد> -o <مجلد_الإخراج> --provider google --engine unity
"""

import argparse
import collections
import contextlib
import csv
import difflib
import io
import json
import os
import gc
import glob
import queue
import re
import struct
import sys
import threading
import time
import types
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

APP_NAME = "معرّب الألعاب - Game Arabizer"
VERSION = "5.234.3"

# PySide6 يُنشئ أنواع Qt عند أول استعمال، فكان أول رسم للبطاقات يُنشئ نحو مئة منها داخل paintEvent والخيوط الخلفية تعمل،
# ويتوقف البرنامج هناك على ويندوز (0xC0000005): 11 من 474 فتحة، وصفر من 552 بهذا السطر.
# تُنشأ كلها عند الاستيراد (نحو 0.15 ث). قبل أي استيراد له.
os.environ.setdefault("PYSIDE6_OPTION_LAZY", "0")

PLAY_ON_START = [None]  # «arabizer play مسار»: لعبة تُشغَّل عند الفتح، ويُغلق البرنامج بعد انتهائها (اختصار Steam)
