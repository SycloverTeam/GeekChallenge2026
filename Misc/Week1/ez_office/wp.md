首先打开word文档，看到 U1lDe3cwcmRfeG1MXw== base64解码得到第一段flag，
```
SYC{w0rd_xmL_
```
因为word文档本质是一个压缩包，所以后缀改为zip然后解压，在word\media里可以看到另一张图片，提取它的盲水印就可以拿到另一段flag
最终flag为
```
SYC{w0rd_xmL_1s_rea11y_fun!}
```