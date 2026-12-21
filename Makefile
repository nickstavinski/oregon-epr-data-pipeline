.PHONY: run test notebook all

run:
	cd src && python run.py

test:
	python -m pytest -q tests

notebook:
	cd notebooks && jupyter nbconvert --to notebook --execute --inplace oregon-epr-data-pipeline.ipynb

all: run test notebook
