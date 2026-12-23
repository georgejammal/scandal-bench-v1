PYTHON ?= $(if $(wildcard .venv/bin/python),.venv/bin/python,python3)
.PHONY: test demo calibrate image docker-test
test:
	$(PYTHON) -m unittest discover -v
demo:
	$(PYTHON) -m examples.check_suite --seeds 1
calibrate:
	$(PYTHON) -m examples.check_suite --seeds 100
image:
	docker build -t scandal-bench-v1 .
docker-test: image
	docker run --rm --read-only --network=none --tmpfs /tmp:size=16m,mode=1777 \
		--entrypoint python -v "$(CURDIR):/test:ro" -w /test scandal-bench-v1 -B -m unittest -q tests.test_experiments tests.test_graph tests.test_oracle tests.test_worlds
