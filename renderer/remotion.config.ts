import { Config } from "@remotion/cli/config";

// 1080x1920 @ 30fps, H.264, SDR (bt709), yuv420p. Bitrate is passed by the pipeline (<20 Mbps).
Config.setVideoImageFormat("jpeg");
Config.setJpegQuality(92);
Config.setCodec("h264");
Config.setPixelFormat("yuv420p");
Config.setColorSpace("bt709");
Config.setChromiumOpenGlRenderer("angle");
Config.setOverwriteOutput(true);
