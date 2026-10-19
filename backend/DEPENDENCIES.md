# Dependency resolution captures the exact tested Python environment in requirements.lock.txt.
# Install it for reproducibility after the first validated setup.

# Google OAuth/OIDC: Authlib 1.9.1 (BSD), joserfc 1.7.5 (BSD).
# RSA/JWT verification: cryptography 50.0.2 (Apache-2.0 OR BSD-3-Clause),
# cffi 2.1.1 (MIT), pycparser 3.11 (BSD). All are free/open-source.
# The existing httpx 0.28.1 integration is supported but emits an upstream
# deprecation notice; migrate to httpx2 only with a separate compatibility audit.
