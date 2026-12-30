export class ArtworkShare {
  readonly url:string; readonly title:string; readonly caption:string;
  constructor(url:string,title:string,caption:string){this.url=url;this.title=title;this.caption=caption;}
  links(text=this.caption){
    const url=encodeURIComponent(this.url),t=encodeURIComponent(text);
    return {x:`https://twitter.com/intent/tweet?text=${t}&url=${url}`,telegram:`https://t.me/share/url?url=${url}&text=${t}`,whatsapp:`https://wa.me/?text=${encodeURIComponent(text+'\n'+this.url)}`};
  }
  text(caption=this.caption){return caption+'\n'+this.url;}
}
