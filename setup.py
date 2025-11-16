#!/usr/bin/env python3
"""
Setup script for GitHub Switcher (ghsw).
"""

from setuptools import setup, find_packages
import os

# Read version from __init__.py
def get_version():
    here = os.path.abspath(os.path.dirname(__file__))
    with open(os.path.join(here, 'ghsw', '__init__.py'), 'r') as f:
        for line in f:
            if line.startswith('__version__'):
                return line.split('=')[1].strip().strip('"').strip("'")
    raise RuntimeError('Unable to find version string.')

# Read README for long description
def get_long_description():
    here = os.path.abspath(os.path.dirname(__file__))
    with open(os.path.join(here, 'README.md'), 'r', encoding='utf-8') as f:
        return f.read()

setup(
    name='ghsw',
    version=get_version(),
    author='GitHub Switcher Contributors',
    author_email='noreply@github.com',
    description='A tool for managing multiple GitHub accounts',
    long_description=get_long_description(),
    long_description_content_type='text/markdown',
    url='https://github.com/hanslauwers/github-switcher',
    packages=find_packages(),
    classifiers=[
        'Development Status :: 3 - Alpha',
        'Intended Audience :: Developers',
        'Topic :: Software Development :: Version Control :: Git',
        'License :: OSI Approved :: MIT License',
        'Programming Language :: Python :: 3',
        'Programming Language :: Python :: 3.8',
        'Programming Language :: Python :: 3.9',
        'Programming Language :: Python :: 3.10',
        'Programming Language :: Python :: 3.11',
    ],
    python_requires='>=3.8',
    install_requires=[
        # No external dependencies for core functionality
    ],
    extras_require={
        'dev': [
            'pytest>=7.0.0',
            'pytest-cov>=4.0.0',
        ],
    },
    entry_points={
        'console_scripts': [
            'ghsw=ghsw.cli:main',
        ],
    },
    project_urls={
        'Bug Reports': 'https://github.com/hanslauwers/github-switcher/issues',
        'Source': 'https://github.com/hanslauwers/github-switcher',
    },
)