.. currentmodule:: discord

.. _intro:

Introduction
==============

This is the documentation for better.py-self, a Python library for automating
Discord user accounts. It is a drop-in fork of discord.py-self: code written for
discord.py-self runs unchanged, and the fork adds bounded caches, visible rate
limits, warm restarts and credential-safe logging.

Prerequisites
---------------

better.py-self works with Python 3.10 or higher. Support for earlier versions of Python
is not provided.


.. _installing:

Installing
-----------

This fork is not published to PyPI: ``pip install discord.py-self`` installs the
upstream library instead. On the ``better-py-self`` branch and its
``better-py-self-vX.Y.Z`` releases, its distribution is named ``better.py-self``
(the fork's ``master`` branch and ``vX.Y.Z`` releases keep upstream's name), and
you still ``import discord``.

If discord.py-self is installed (upstream, or this fork's ``master`` or a
``vX.Y.Z`` release), uninstall it first with ``python3 -m pip uninstall discord.py-self``. Both
install the same ``discord`` package, so pip would keep both, and uninstalling
either one later deletes the files the other needs. ``python3 -m discord -v``
warns when both are installed, and labels the library ``discord.py-self``
instead of ``better.py-self`` when the files on disk are upstream's (or from this
fork's ``master`` or a ``vX.Y.Z`` release). A package that depends on ``discord.py-self`` pulls upstream from PyPI over this fork's
files, and ``pip install better.py-self`` does not install this fork either.

Install it from the repository's ``better-py-self`` branch: ::

    python3 -m pip install -U git+https://github.com/Demonic1594/better.py-self.git@better-py-self

If you are using Windows, then the following should be used instead: ::

    py -3 -m pip install -U git+https://github.com/Demonic1594/better.py-self.git@better-py-self

Each ``better-py-self-vX.Y.Z`` `release <https://github.com/Demonic1594/better.py-self/releases>`_
also has a wheel that pip can install from its URL.

To get voice support, add the ``[voice]`` extra, which installs PyNaCl and ``davey``: ::

    python3 -m pip install -U "better.py-self[voice] @ git+https://github.com/Demonic1594/better.py-self.git@better-py-self"

The ``[speed]`` extra (orjson, mmh3, zstandard, Brotli and aiodns) is recommended and makes
gateway event handling faster; extras combine as ``[voice,speed]``.

On Linux environments, building the voice dependencies may require the following packages:

- `libffi <https://github.com/libffi/libffi>`_
- `python3-dev <https://packages.debian.org/python3-dev>`_

For a Debian-based system, the following command will get these dependencies:

.. code-block:: shell

    $ apt install libffi-dev python3-dev

Remember to check your permissions!

Virtual Environments
~~~~~~~~~~~~~~~~~~~~~

Sometimes you want to keep libraries from polluting system installs or use a different version of
libraries than the ones installed on the system. You might also not have permissions to install libraries system-wide.
For this purpose, the standard library as of Python 3.3 comes with a concept called "Virtual Environment"s to
help maintain these separate versions.

A more in-depth tutorial is found on :doc:`py:tutorial/venv`.

However, for the quick and dirty:

1. Go to your project's working directory:

    .. code-block:: shell

        $ cd your-bot-source
        $ python3 -m venv bot-env

2. Activate the virtual environment:

    .. code-block:: shell

        $ source bot-env/bin/activate

    On Windows you activate it with:

    .. code-block:: shell

        $ bot-env\Scripts\activate.bat

3. Use pip like usual:

    .. code-block:: shell

        $ pip install -U git+https://github.com/Demonic1594/better.py-self.git@better-py-self

Congratulations. You now have a virtual environment all set up.

Basic Concepts
---------------

The library revolves around the concept of :ref:`events <discord-api-events>`.
An event is something you listen to and then respond to. For example, when a message
happens, you will receive an event about it that you can respond to.

A quick example to showcase how events work:

.. code-block:: python3

    import discord

    class MyClient(discord.Client):
        async def on_ready(self):
            print(f'Logged on as {self.user}!')

        async def on_message(self, message):
            print(f'Message from {message.author}: {message.content}')

    client = MyClient()
    client.run('token')
