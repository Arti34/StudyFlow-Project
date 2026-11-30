# Optional base-R reference implementation. Run: Rscript r_reference/content_ranker.R "python data mining"
# This is a distinct demonstration of the CMPE 256 vector-space scoring idea.
# It does not claim to implement collaborative filtering.
args <- commandArgs(trailingOnly=TRUE)
query <- if (length(args)>0) paste(args,collapse=" ") else "python data mining"
file <- "data/demo/resources.csv"
if (!file.exists(file)) stop("Run from project root and generate demo data first")
courses <- read.csv(file,stringsAsFactors=FALSE)
text <- paste(courses$title,courses$description,courses$topics)
tokenize <- function(s) {
  s <- tolower(gsub("[^a-zA-Z0-9 ]"," ",s))
  z <- strsplit(s,"[[:space:]]+")[[1]]
  z[nchar(z)>2]
}
docs <- lapply(text,tokenize)
vocab <- sort(unique(unlist(c(docs,list(tokenize(query))))))
if(length(vocab)==0)stop("No vocabulary")
tf <- matrix(0,nrow=length(docs),ncol=length(vocab))
for(i in seq_along(docs)) tf[i,] <- as.numeric(table(factor(docs[[i]],levels=vocab)))
df <- colSums(tf>0)
idf <- log((1+nrow(tf))/(1+df))+1
mat <- sweep(tf,2,idf,"*")
q <- as.numeric(table(factor(tokenize(query),levels=vocab)))*idf
norm <- function(x)sqrt(sum(x*x))
scores <- as.vector(mat%*%q)/(sqrt(rowSums(mat^2))*norm(q)+1e-9)
result <- data.frame(title=courses$title,score=round(scores,3))
print(head(result[order(-result$score),],5),row.names=FALSE)
