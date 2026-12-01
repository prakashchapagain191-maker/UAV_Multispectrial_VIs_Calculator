"""Tkinter desktop interface for multispectral vegetation index analysis."""
import queue, threading, traceback
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import numpy as np
import rasterio
from core.indices import INDEX_INFO, required
from core.processor import run, BANDS

class App(tk.Tk):
    def __init__(self):
        super().__init__();self.title('UAV Multispectral Vegetation Index Generator');self.geometry('1050x840');self.minsize(900,650)
        self.files=[];self.bandchoices={};self.bandvars={};self.events=queue.Queue();self.worker=None;self.cancel=threading.Event()
        self.out=tk.StringVar();self.mask=tk.StringVar();self.scale=tk.StringVar(value='1');self.epsg=tk.StringVar()
        self.stats=tk.BooleanVar(value=True);self.hist=tk.BooleanVar(value=True);self.pdf=tk.BooleanVar(value=True)
        self.preview_output=tk.BooleanVar(value=False);self.corr=tk.BooleanVar(value=True);self.pyramids=tk.BooleanVar(value=False)
        self.sample=tk.StringVar(value='100000');self.scatter_x=tk.StringVar();self.scatter_y=tk.StringVar()
        self._build();self.after(100,self._poll)
    def _build(self):
        nb=ttk.Notebook(self);nb.pack(fill='both',expand=True,padx=12,pady=10)
        self.tab_input=ttk.Frame(nb,padding=12);self.tab_vi=ttk.Frame(nb,padding=12);self.tab_output=ttk.Frame(nb,padding=12);self.tab_run=ttk.Frame(nb,padding=12)
        for name,tab in [('1. Input & Bands',self.tab_input),('2. Indices',self.tab_vi),('3. Output & Analysis',self.tab_output),('4. Processing',self.tab_run)]:nb.add(tab,text=name)
        t=self.tab_input
        ttk.Label(t,text='Input multispectral imagery',font=('Segoe UI',13,'bold')).pack(anchor='w')
        ttk.Label(t,text='Select ONE multiband GeoTIFF, or multiple single-band GeoTIFFs already aligned to the same pixel grid.').pack(anchor='w',pady=5)
        bar=ttk.Frame(t);bar.pack(fill='x',pady=5)
        ttk.Button(bar,text='Choose multiband GeoTIFF',command=self._one).pack(side='left',padx=3)
        ttk.Button(bar,text='Choose separate band files',command=self._many).pack(side='left',padx=3)
        self.filelist=tk.Listbox(t,height=4);self.filelist.pack(fill='x',pady=5)
        ttk.Label(t,text='Band assignments (inspect sensor/Pix4D metadata; never assume the band order)',font=('Segoe UI',11,'bold')).pack(anchor='w',pady=(10,3))
        self.mapping_frame=ttk.Frame(t);self.mapping_frame.pack(fill='x')
        ttk.Label(t,text='Reflectance scaling: divide stored pixel values by this number').pack(anchor='w',pady=(12,2))
        scale_row=ttk.Frame(t);scale_row.pack(fill='x');ttk.Entry(scale_row,textvariable=self.scale,width=14).pack(side='left');ttk.Label(scale_row,text='  1 = 0–1 reflectance; 10000 = reflectance stored as 0–10000').pack(side='left')
        ttk.Label(t,text='Important: raw digital numbers are NOT reflectance. Use calibrated orthomosaics.',foreground='#965b1a').pack(anchor='w',pady=6)
        ttk.Label(t,text='Optional study-area shapefile / GeoPackage').pack(anchor='w',pady=(10,2))
        self._browse_row(t,self.mask,lambda: filedialog.askopenfilename(filetypes=[('Vector polygons','*.shp *.gpkg'),('All files','*.*')]))
        ttk.Button(t,text='Preview RGB and mask',command=self._preview).pack(anchor='w',pady=10)
        t=self.tab_vi;ttk.Label(t,text='Select vegetation indices',font=('Segoe UI',13,'bold')).pack(anchor='w')
        buttons=ttk.Frame(t);buttons.pack(fill='x',pady=5)
        ttk.Button(buttons,text='Select all available',command=lambda:self._all(True)).pack(side='left',padx=2)
        ttk.Button(buttons,text='Clear',command=lambda:self._all(False)).pack(side='left',padx=2)
        self.vi_vars={}
        grid=ttk.Frame(t);grid.pack(fill='both',expand=True)
        for i,(name,(title,formula,bands)) in enumerate(INDEX_INFO.items()):
            v=tk.BooleanVar(value=name in ('NDVI','GNDVI','NDRE','SAVI','EVI2'));self.vi_vars[name]=v
            cell=ttk.Frame(grid);cell.grid(row=i//2,column=i%2,sticky='nw',padx=8,pady=6)
            ttk.Checkbutton(cell,text=f'{name} — {title}',variable=v).pack(anchor='w')
            ttk.Label(cell,text=f'{formula}   [{bands}]',foreground='#586b61',wraplength=410).pack(anchor='w')
        t=self.tab_output;ttk.Label(t,text='Output folder',font=('Segoe UI',13,'bold')).pack(anchor='w')
        self._browse_row(t,self.out,lambda:filedialog.askdirectory())
        ttk.Label(t,text='Optional output EPSG (blank keeps source CRS)').pack(anchor='w',pady=(14,3))
        ttk.Entry(t,textvariable=self.epsg,width=16).pack(anchor='w')
        ttk.Label(t,text='Optional analysis and exports',font=('Segoe UI',11,'bold')).pack(anchor='w',pady=(15,4))
        for text,var in [('Calculate descriptive statistics + CSV',self.stats),('Generate improved histograms (sampled pixels)',self.hist),('Generate PDF report',self.pdf),('Generate index PNG map previews',self.preview_output),('Build GeoTIFF overviews (pyramids)',self.pyramids),('Calculate exact Pearson correlation matrix + heatmap + scatterplot',self.corr)]:ttk.Checkbutton(t,text=text,variable=var).pack(anchor='w',pady=4)
        ttk.Label(t,text='Correlation scatterplot: choose two selected indices').pack(anchor='w',pady=(14,3))
        pair=ttk.Frame(t);pair.pack(anchor='w');self.xcombo=ttk.Combobox(pair,textvariable=self.scatter_x,values=list(INDEX_INFO),width=15,state='readonly');self.xcombo.pack(side='left',padx=3)
        ttk.Label(pair,text='vs').pack(side='left');self.ycombo=ttk.Combobox(pair,textvariable=self.scatter_y,values=list(INDEX_INFO),width=15,state='readonly');self.ycombo.pack(side='left',padx=3)
        self.scatter_x.set('NDVI');self.scatter_y.set('NDRE')
        ttk.Label(t,text='Maximum sampled pixels for histograms and scatterplot (exact correlation uses all valid pairs)').pack(anchor='w',pady=(14,3))
        ttk.Entry(t,textvariable=self.sample,width=18).pack(anchor='w')
        ttk.Label(t,text='Tip: statistics and correlation are calculated during raster processing; PNG plots use a bounded sample.',foreground='#586b61').pack(anchor='w',pady=15)
        t=self.tab_run;ttk.Label(t,text='Processing status',font=('Segoe UI',13,'bold')).pack(anchor='w')
        btns=ttk.Frame(t);btns.pack(fill='x',pady=8)
        self.startbtn=ttk.Button(btns,text='Start processing',command=self._start);self.startbtn.pack(side='left',padx=3)
        ttk.Button(btns,text='Cancel',command=self.cancel.set).pack(side='left',padx=3)
        self.progress=ttk.Progressbar(t,maximum=100);self.progress.pack(fill='x',pady=7)
        self.status=ttk.Label(t,text='Ready');self.status.pack(anchor='w')
        self.log=tk.Text(t,height=23,wrap='word',state='disabled');self.log.pack(fill='both',expand=True,pady=8)
        ttk.Label(t,text='Index completion messages appear after the shared fast tile-by-tile processing pass.').pack(anchor='w')
    def _browse_row(self,parent,var,dialog):
        row=ttk.Frame(parent);row.pack(fill='x',pady=3);ttk.Entry(row,textvariable=var).pack(side='left',fill='x',expand=True)
        ttk.Button(row,text='Browse',command=lambda:self._setpath(var,dialog)).pack(side='left',padx=5)
    def _setpath(self,var,dialog):
        p=dialog()
        if p:var.set(p)
    def _one(self):
        p=filedialog.askopenfilename(filetypes=[('GeoTIFF','*.tif *.tiff'),('All files','*.*')])
        if p:self._setfiles([p])
    def _many(self):
        p=filedialog.askopenfilenames(filetypes=[('GeoTIFF','*.tif *.tiff'),('All files','*.*')])
        if p:self._setfiles(list(p))
    def _setfiles(self,files):
        try:
            datasets=[rasterio.open(p) for p in files]
            try:
                base=datasets[0]
                for ds in datasets[1:]:
                    if ds.crs!=base.crs or ds.transform!=base.transform or ds.width!=base.width or ds.height!=base.height:raise ValueError('Separate rasters must have matching CRS, pixel grid, and dimensions')
                self.files=files;self.filelist.delete(0,'end');self.bandchoices={}
                for i,ds in enumerate(datasets):
                    self.filelist.insert('end',f'{Path(files[i]).name} | {ds.count} band(s) | {ds.width} × {ds.height} | {ds.crs}')
                    for j in range(1,ds.count+1):
                        desc=ds.descriptions[j-1] or ''
                        label=f'{i+1}:{j} — {Path(files[i]).name} / band {j} {desc}'
                        self.bandchoices[label]=(i,j)
                for w in self.mapping_frame.winfo_children():w.destroy()
                choices=list(self.bandchoices)
                for k,name in enumerate(BANDS):
                    ttk.Label(self.mapping_frame,text=name,width=12).grid(row=k,column=0,sticky='w',pady=2)
                    var=self.bandvars.get(name,tk.StringVar());self.bandvars[name]=var
                    ttk.Combobox(self.mapping_frame,textvariable=var,values=['Not available']+choices,width=70,state='readonly').grid(row=k,column=1,sticky='w')
                    candidate=next((v for v in choices if name.lower() in v.lower().split('/ band')[-1]),None)
                    if candidate:var.set(candidate)
                    elif k<len(choices):var.set(choices[k])
                    else:var.set('Not available')
                messagebox.showinfo('Input loaded','Review every band assignment and reflectance scaling before processing.')
            finally:
                for ds in datasets:ds.close()
        except Exception as exc:messagebox.showerror('Input error',str(exc))
    def _all(self,value):
        for v in self.vi_vars.values():v.set(value)
    def _mapping(self):
        return {name:self.bandchoices[var.get()] for name,var in self.bandvars.items() if var.get() in self.bandchoices}
    def _preview(self):
        if not self.files:return messagebox.showwarning('Preview','Choose input imagery first')
        try:
            import matplotlib.pyplot as plt
            from rasterio.enums import Resampling
            from rasterio.features import rasterize
            from core.processor import mask_geometries
            mapping=self._mapping();need=['Red','Green','Blue']
            if not all(k in mapping for k in need):return messagebox.showwarning('Preview','Map Red, Green and Blue to preview true color')
            with rasterio.open(self.files[0]) as base:
                h=max(1,round(base.height/max(1,base.width/1100,base.height/900)));w=max(1,round(base.width/max(1,base.width/1100,base.height/900)))
                bands=[]
                for name in need:
                    fi,bi=mapping[name]
                    with rasterio.open(self.files[fi]) as ds:bands.append(ds.read(bi,out_shape=(h,w),resampling=Resampling.nearest).astype('float32'))
                rgb=np.stack(bands,axis=-1)
                lo=np.percentile(rgb,[2],axis=(0,1));hi=np.percentile(rgb,[98],axis=(0,1))
                rgb=np.clip((rgb-lo)/(hi-lo+1e-6),0,1)
                fig,ax=plt.subplots(figsize=(9,6));ax.imshow(rgb);ax.set_title('Downsampled RGB preview (contrast stretched)')
                if self.mask.get().strip():
                    geoms=mask_geometries(self.mask.get().strip(),base.crs)
                    from affine import Affine
                    t=base.transform*Affine.scale(base.width/w,base.height/h)
                    raster=rasterize([(g,1) for g in geoms],out_shape=(h,w),transform=t,fill=0)
                    ax.contour(raster,levels=[.5],colors=['yellow'],linewidths=1)
                ax.axis('off');plt.show()
        except Exception as exc:messagebox.showerror('Preview failed',str(exc))
    def _start(self):
        try:
            if self.worker and self.worker.is_alive():return
            names=[n for n,v in self.vi_vars.items() if v.get()]
            mapping=self._mapping()
            if not self.files or not self.out.get().strip():raise ValueError('Choose input and output paths')
            if not names:raise ValueError('Select at least one vegetation index')
            if float(self.scale.get())<=0:raise ValueError('Reflectance divisor must be positive')
            for n in names:
                absent=set(required(n))-set(mapping)
                if absent:raise ValueError(f'{n} requires missing band(s): {", ".join(absent)}')
            if self.corr.get() and len(names)<2:raise ValueError('Correlation needs at least two selected indices')
            if self.corr.get() and (self.scatter_x.get() not in names or self.scatter_y.get() not in names or self.scatter_x.get()==self.scatter_y.get()):raise ValueError('Scatterplot X and Y must be two different selected indices')
            lim=int(self.sample.get());
            if not 1000<=lim<=500000:raise ValueError('Sample limit must be 1,000–500,000')
            cfg=dict(files=self.files.copy(),mapping=mapping,indices=names,output=self.out.get().strip(),scale=float(self.scale.get()),mask=self.mask.get().strip() or None,epsg=self.epsg.get().strip(),stats=self.stats.get(),hist=self.hist.get(),pdf=self.pdf.get(),preview=self.preview_output.get(),pyramids=self.pyramids.get(),correlation=self.corr.get(),scatter_pair=(self.scatter_x.get(),self.scatter_y.get()),sample_limit=lim)
            self.cancel.clear();self.progress['value']=0;self.startbtn['state']='disabled';self._write('Starting new processing job')
            self.worker=threading.Thread(target=self._work,args=(cfg,),daemon=True);self.worker.start()
        except Exception as exc:messagebox.showerror('Configuration error',str(exc))
    def _work(self,cfg):
        try:
            result=run(cfg,lambda s,p:self.events.put(('progress',s,p)),self.cancel)
            self.events.put(('done',result))
        except Exception as exc:self.events.put(('error',str(exc)+'\n'+traceback.format_exc()))
    def _write(self,s):
        self.log['state']='normal';self.log.insert('end',s+'\n');self.log.see('end');self.log['state']='disabled'
    def _poll(self):
        try:
            while True:
                event=self.events.get_nowait()
                if event[0]=='progress':
                    _,s,p=event;self.status.config(text=s);self.progress['value']=p;self._write(s)
                elif event[0]=='done':
                    self.startbtn['state']='normal';messagebox.showinfo('Completed','Outputs saved to '+event[1]['output'])
                elif event[0]=='error':
                    self.startbtn['state']='normal';self._write(event[1]);messagebox.showerror('Processing failed',event[1].split('\n')[0])
        except queue.Empty:pass
        self.after(100,self._poll)

if __name__=='__main__':App().mainloop()
