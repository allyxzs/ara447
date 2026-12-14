.PHONY: demo scan serve grafico testes ajuda

demo:
	PYTHONDONTWRITEBYTECODE=1 ./bin/ara447 demo

scan:
	PYTHONDONTWRITEBYTECODE=1 ./bin/ara447 scan $(PASTA)

serve:
	PYTHONDONTWRITEBYTECODE=1 ./bin/ara447 serve

grafico:
	PYTHONDONTWRITEBYTECODE=1 ./bin/ara447 grafico

testes:
	PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -v

ajuda:
	./bin/ara447 help
