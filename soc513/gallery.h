// 連番の大小で順序を決める。RTC、索引、全画像を載せる RAM は不要。
#include <dirent.h>
#include <setjmp.h>
struct decode_error { struct jpeg_error_mgr base; jmp_buf jump; };
static void rejected(j_common_ptr ctx) {
    longjmp(((struct decode_error *)ctx->err)->jump,1);
}

static int thumbnail(FILE *file) {
    struct jpeg_decompress_struct *j=calloc(1,sizeof *j);
    if (!j) return -1;
    struct decode_error error;
    j->err=jpeg_std_error(&error.base);
    error.base.error_exit=rejected;
    volatile int rc=-1;
    if (setjmp(error.jump)) goto end;
    jpeg_create_decompress(j);
    jpeg_stdio_src(j,file);
    if (jpeg_read_header(j,TRUE)!=JPEG_HEADER_OK || j->image_width!=W ||
        j->image_height!=H || j->num_components!=3 || jpeg_has_multiple_scans(j)) goto end;
    // 自機の逐次 JPEG を 1/8 で復号し、1行ずつ 320×180 に拡大する。
    j->scale_num=1; j->scale_denom=8; j->out_color_space=JCS_RGB;
    if (!jpeg_start_decompress(j) || j->output_width!=288 || j->output_height!=162 ||
        j->output_components!=3) goto end;
    JSAMPLE pixels[288*3];
    JSAMPROW row=pixels;
    unsigned y=0;
    while (j->output_scanline<162) {
        if (jpeg_read_scanlines(j,&row,1)!=1) goto end;
        while (y<180 && y*162/180<j->output_scanline) {
            for (unsigned x=0;x<320;x++) put565(x,y,pixels+(x*288/320)*3);
            y++;
        }
    }
    if (jpeg_finish_decompress(j) && !error.base.num_warnings) rc=0;
end:
    jpeg_destroy_decompress(j);
    free(j);
    return rc;
}

static int gallery(unsigned *current,int direction) {
    DIR *dir=opendir(".");
    if (!dir) return -1;
    unsigned nearest=0,edge=0;
    struct dirent *e;
    errno=0;
    while ((e=readdir(dir))) {
        const char *s=e->d_name;
        if (strlen(s)!=15 || strncmp(s,"IMG",3) || strspn(s+3,"0123456789")!=8 ||
            strcmp(s+11,".JPG")) continue;
        unsigned id=strtoul(s+3,NULL,10);
        if (!id) continue;
        if (!edge || (direction>0 ? id<edge : id>edge)) edge=id;
        if (direction>0 ? id>*current && (!nearest || id<nearest) :
                           id<*current && id>nearest) nearest=id;
    }
    int bad=errno;
    closedir(dir);
    if (bad) return -1;
    *current=nearest?nearest:edge;
    memset(lcd,0,sizeof lcd);
    if (!*current) return 0;
    char name[24];
    snprintf(name,sizeof name,"IMG%08u.JPG",*current);
    int fd=open(name,O_RDONLY|O_NONBLOCK|O_NOFOLLOW);
    struct stat st;
    if (fd<0) return -1;
    FILE *f=NULL;
    if (!fstat(fd,&st) && S_ISREG(st.st_mode) && st.st_size>0 &&
        st.st_size<=16*1024*1024) f=fdopen(fd,"rb");
    if (!f) { close(fd); return -1; }
    int result=thumbnail(f);
    fclose(f);
    return result;
}
