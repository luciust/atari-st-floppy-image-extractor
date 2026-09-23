from setuptools import setup, find_packages

setup(
    name="atari-st-floppy-image-extractor",
    version="1.0.0",
    description="A TUI & CLI application to inspect and extract files from Atari ST floppy disk images (.st, .msa)",
    author="Antigravity Team",
    packages=find_packages(),
    install_requires=[
        "textual>=0.80.0",
        "rich>=13.0.0",
    ],
    entry_points={
        "console_scripts": [
            "atari-st-extractor=atari_st_extractor.cli:main",
        ],
    },
    python_requires=">=3.8",
)
