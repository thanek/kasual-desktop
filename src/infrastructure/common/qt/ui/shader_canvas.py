"""A fragment shader drawn off screen into pictures, wherever the system offers desktop OpenGL."""

import logging

from PyQt6.QtCore import QSize
from PyQt6.QtGui import QImage, QOffscreenSurface, QOpenGLContext, QSurfaceFormat, QVector2D, QVector3D
from PyQt6.QtOpenGL import (QOpenGLFramebufferObject, QOpenGLShader, QOpenGLShaderProgram,
                            QOpenGLVersionFunctionsFactory, QOpenGLVersionProfile)

logger = logging.getLogger(__name__)

Uniform = float | QVector2D | QVector3D

_VERTEX = """
attribute vec2 corner;
void main() { gl_Position = vec4(corner, 0.0, 1.0); }
"""
_CORNERS = [QVector2D(-1, -1), QVector2D(1, -1), QVector2D(-1, 1), QVector2D(1, 1)]
_GL_TRIANGLE_STRIP = 0x0005


class ShaderCanvas:
    def __init__(self, context: QOpenGLContext, surface: QOffscreenSurface, gl,
                 program: QOpenGLShaderProgram) -> None:
        self._context = context
        self._surface = surface
        self._gl = gl
        self._program = program
        self._target: QOpenGLFramebufferObject | None = None

    def paint(self, size: QSize, uniforms: dict[str, Uniform]) -> QImage:
        self._context.makeCurrent(self._surface)
        if self._target is None or self._target.size() != size:
            self._target = QOpenGLFramebufferObject(size)
        self._target.bind()
        self._gl.glViewport(0, 0, size.width(), size.height())
        self._program.bind()
        for name, value in uniforms.items():
            self._program.setUniformValue(name, value)
        self._program.enableAttributeArray(0)
        self._program.setAttributeArray(0, _CORNERS)
        self._gl.glDrawArrays(_GL_TRIANGLE_STRIP, 0, len(_CORNERS))
        self._program.disableAttributeArray(0)
        picture = self._target.toImage()
        self._target.release()
        return picture

    def close(self) -> None:
        self._context.makeCurrent(self._surface)
        self._target = None
        self._program.removeAllShaders()
        self._context.doneCurrent()


def shader_canvas(fragment: str) -> ShaderCanvas | None:
    wanted = QSurfaceFormat()
    wanted.setRenderableType(QSurfaceFormat.RenderableType.OpenGL)
    context = QOpenGLContext()
    context.setFormat(wanted)
    surface = QOffscreenSurface()
    if not context.create() or context.isOpenGLES():
        logger.warning("No desktop OpenGL here: the animated wallpaper falls back to a still one")
        return None
    surface.setFormat(context.format())
    surface.create()
    if not context.makeCurrent(surface):
        logger.warning("Cannot draw with OpenGL here: the animated wallpaper falls back to a still one")
        return None
    gl = _functions(context)
    program = _program(fragment)
    if gl is None or program is None:
        return None
    return ShaderCanvas(context, surface, gl, program)


def _functions(context: QOpenGLContext):
    profile = QOpenGLVersionProfile()
    profile.setVersion(2, 0)
    gl = QOpenGLVersionFunctionsFactory.get(profile, context)
    if gl is None:
        logger.warning("OpenGL 2.0 is missing: the animated wallpaper falls back to a still one")
        return None
    gl.initializeOpenGLFunctions()
    return gl


def _program(fragment: str) -> QOpenGLShaderProgram | None:
    program = QOpenGLShaderProgram()
    built = (program.addShaderFromSourceCode(QOpenGLShader.ShaderTypeBit.Vertex, _VERTEX)
             and program.addShaderFromSourceCode(QOpenGLShader.ShaderTypeBit.Fragment, fragment))
    program.bindAttributeLocation("corner", 0)
    if not built or not program.link():
        logger.warning("The wallpaper shader did not build: %s", program.log())
        return None
    return program
