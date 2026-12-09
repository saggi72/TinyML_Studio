"""Deployment adapter registry.

The registry itself lives in :mod:`tinyml.domain.deployment.registry` because it manages
domain contracts. Concrete deployment adapters (exporters, converters, compilers,
code generators, hardware adapters, packagers, benchmark adapters) are added in later
phases; this package will host them.
"""
