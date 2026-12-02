"""Include the repository's sample songs in wheels and portable builds."""

from pathlib import Path

from setuptools import setup
from setuptools.command.build_py import build_py


class BuildWithSamples(build_py):
    def run(self):
        super().run()
        destination = Path(self.build_lib) / "chord_editor" / "assets" / "samples"
        self.mkpath(str(destination))
        for source in sorted(Path("samples").glob("*.cho")):
            if source.is_file():
                self.copy_file(str(source), str(destination / source.name))


setup(cmdclass={"build_py": BuildWithSamples})
