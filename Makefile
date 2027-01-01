.PHONY: verify test diagram
verify:
	bash scripts/verify_all.sh

test:
	python3 -m unittest discover -s tests -v

diagram:
	python3 visualizer/build_html.py --manifest templates/circuit.manifest.example.json --out circuit-diagram.html
