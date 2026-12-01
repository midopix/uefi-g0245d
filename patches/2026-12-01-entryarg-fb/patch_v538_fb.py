import sys

P = "/home/myth/g0245d-clean/Mu-Silicium/Silicon/Silicium/SiliciumPkg/Drivers/SimpleFbDxe/SimpleFb.c"
s = open(P, encoding="utf-8").read()

DEFS = "#define G0245D_PANEL_TRANSFORM  1\n#define G0245D_PANEL_XOFF       300\n\n"

HELPER = '''#if G0245D_PANEL_TRANSFORM
//
// g0245d v538: this panel does not scan the framebuffer out linearly.  The
// XNU console compensates the same way (kernel g0245d_con_px):
// a 180-degree scan (both axes mirrored) plus a horizontal rotation of
// ~300 px, i.e.
//
//     panel_x = (Width  - 1 - x - 300) mod Width
//     panel_y =  Height - 1 - y
//
// Writing straight through FrameBufferBlt showed the UI upside down and split
// by the wrap, so draw through this mapping instead.
//
STATIC
VOID
G0245dPanelStore (
  IN EFI_GRAPHICS_OUTPUT_PROTOCOL         *This,
  IN UINTN                                 X,
  IN UINTN                                 Y,
  IN CONST EFI_GRAPHICS_OUTPUT_BLT_PIXEL  *Pixel
  )
{
  UINT8   *Base   = (UINT8 *)(UINTN)This->Mode->FrameBufferBase;
  UINTN    Width  = This->Mode->Info->HorizontalResolution;
  UINTN    Height = This->Mode->Info->VerticalResolution;
  UINTN    Stride = This->Mode->Info->PixelsPerScanLine;
  INTN     PanelX;
  UINTN    PanelY;
  UINT8   *Dst;

  if ((X >= Width) || (Y >= Height)) {
    return;
  }

  PanelX = (INTN)(Width - 1 - X) - G0245D_PANEL_XOFF;
  while (PanelX < 0) {
    PanelX += (INTN)Width;
  }
  PanelY = Height - 1 - Y;

  //
  // 24bpp PixelBitMask: R 0x00FF0000, G 0x0000FF00, B 0x000000FF.
  //
  Dst    = Base + (PanelY * Stride + (UINTN)PanelX) * 3;
  Dst[0] = Pixel->Blue;
  Dst[1] = Pixel->Green;
  Dst[2] = Pixel->Red;
}
#endif

'''

anchor = "EFI_STATUS\nFrameBufferGopBlt ("
if anchor not in s:
    print("GopBlt anchor missing")
    sys.exit(1)
s = s.replace(anchor, HELPER + anchor, 1)

OLD = """  // Draw to Frame Buffer
  Status = FrameBufferBlt (FrameBufferConfiguration, BltBuffer, BltOperation, SourceX, SourceY, DestinationX, DestinationY, Width, Height, Delta);"""

NEW = """#if G0245D_PANEL_TRANSFORM
  Status = EFI_SUCCESS;

  if (BltOperation == EfiBltVideoFill) {
    UINTN  Row;
    UINTN  Col;

    for (Row = 0; Row < Height; Row++) {
      for (Col = 0; Col < Width; Col++) {
        G0245dPanelStore (This, DestinationX + Col, DestinationY + Row, BltBuffer);
      }
    }
  } else if (BltOperation == EfiBltBufferToVideo) {
    UINTN  Row;
    UINTN  Col;
    UINTN  SrcDelta = (Delta == 0) ? Width : (Delta / sizeof (EFI_GRAPHICS_OUTPUT_BLT_PIXEL));

    for (Row = 0; Row < Height; Row++) {
      for (Col = 0; Col < Width; Col++) {
        G0245dPanelStore (
          This,
          DestinationX + Col,
          DestinationY + Row,
          BltBuffer + (SourceY + Row) * SrcDelta + (SourceX + Col)
          );
      }
    }
  } else {
    Status = FrameBufferBlt (FrameBufferConfiguration, BltBuffer, BltOperation, SourceX, SourceY, DestinationX, DestinationY, Width, Height, Delta);
  }
#else
  // Draw to Frame Buffer
  Status = FrameBufferBlt (FrameBufferConfiguration, BltBuffer, BltOperation, SourceX, SourceY, DestinationX, DestinationY, Width, Height, Delta);
#endif"""

if OLD not in s:
    print("call anchor missing")
    sys.exit(1)
s = s.replace(OLD, NEW, 1)

s = DEFS + s
open(P, "w", encoding="utf-8").write(s)
print("ok: defines + helper(before GopBlt) + transformed blit")
