import json
import re
from urllib.error import URLError
from urllib.request import urlopen

from rest_framework.exceptions import APIException, NotFound, ValidationError


class ViaCEPUnavailable(APIException):
    status_code = 503
    default_detail = "Não foi possível consultar o ViaCEP no momento."
    default_code = "viacep_unavailable"


def lookup_cep(cep):
    cep = str(cep).strip()
    if not re.fullmatch(r"\d{5}-?\d{3}", cep):
        raise ValidationError({"cep": "Informe um CEP válido com 8 dígitos."})

    cep_numerico = cep.replace("-", "")
    url = f"https://viacep.com.br/ws/{cep_numerico}/json/"

    try:
        with urlopen(url, timeout=5) as response:
            data = json.loads(response.read().decode("utf-8"))
    except (URLError, TimeoutError, OSError, UnicodeError, json.JSONDecodeError) as error:
        raise ViaCEPUnavailable() from error

    if not isinstance(data, dict):
        raise ViaCEPUnavailable()

    if data.get("erro"):
        raise NotFound("CEP não encontrado na base do ViaCEP.")

    return {
        "cep": data.get("cep", cep_numerico),
        "logradouro": data.get("logradouro", ""),
        "complemento": data.get("complemento", ""),
        "bairro": data.get("bairro", ""),
    }
