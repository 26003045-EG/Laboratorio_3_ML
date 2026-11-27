import json

import httpx2
import langchain_openai

from nova.modelo import Extractor


def test_salida_estructurada_y_uso(monkeypatch):
    chat_openai = langchain_openai.ChatOpenAI

    def responder(solicitud):
        payload = json.loads(solicitud.content)
        assert solicitud.url.path == "/api/v1/chat/completions"
        assert payload["response_format"]["type"] == "json_schema"
        assert payload["response_format"]["json_schema"]["strict"] is True
        assert payload["usage"]["include"] is True
        return httpx2.Response(200, json={
            "id": "gen-prueba", "object": "chat.completion", "created": 1,
            "model": payload["model"],
            "choices": [{
                "index": 0, "finish_reason": "stop",
                "message": {"role": "assistant", "content": json.dumps({
                    "pedido": True, "habitual": False, "menciones": [{
                        "texto": "2 de kola 600", "producto": "kola 600", "candidatos": ["B01"],
                        "cantidad": 2, "unidad": "venta", "operacion": "sumar",
                    }],
                })},
            }],
            "usage": {"prompt_tokens": 40, "completion_tokens": 20, "total_tokens": 60, "cost": 0.001},
        })

    monkeypatch.setenv("OPENROUTER_API_KEY", "local-test-only")
    with httpx2.Client(transport=httpx2.MockTransport(responder)) as cliente:
        monkeypatch.setattr(langchain_openai, "ChatOpenAI", lambda **kwargs: chat_openai(http_client=cliente, **kwargs))
        modelo = Extractor([["B01", "Kola Norte 600 ml", "fardo", ["kola 600"]]])
        interpretacion, uso = modelo.extraer(["2 de kola 600"])

    assert interpretacion.menciones[0].cantidad == 2
    assert uso["tokens_entrada"] == 40
    assert uso["tokens_salida"] == 20
    assert uso["costo_usd"] == 0.001

