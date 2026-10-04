from setuptools import setup, find_packages

setup(
    name="memorygraph",
    version="0.1.0",
    packages=find_packages(),
    install_requires=[
        "jinja2>=3.0.0",
        "pillow>=9.0.0",
        "tqdm>=4.60.0",
        "networkx>=2.8",
    ],
    entry_points={
        "console_scripts": [
            "memorygraph=memorygraph.cli:main",
        ],
    },
)
