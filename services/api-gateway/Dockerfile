# syntax=docker/dockerfile:1
# Imagen del servicio api-gateway. Se construye desde la raíz del repositorio:
#   docker build -f services/api-gateway/Dockerfile -t wsm-api-gateway .

FROM mcr.microsoft.com/dotnet/sdk:8.0 AS build
WORKDIR /src
COPY Directory.Build.props ./
COPY services/api-gateway/src/ services/api-gateway/src/
RUN dotnet restore services/api-gateway/src/ApiGateway.csproj
RUN dotnet publish services/api-gateway/src/ApiGateway.csproj -c Release -o /app/publish --no-restore /p:UseAppHost=false

FROM mcr.microsoft.com/dotnet/aspnet:8.0 AS runtime
WORKDIR /app
ENV ASPNETCORE_HTTP_PORTS=8080
ENV Urls=http://+:8080
EXPOSE 8080
COPY --from=build /app/publish .
# Usuario sin privilegios incluido en las imágenes oficiales de .NET 8
USER app
ENTRYPOINT ["dotnet", "WorkSpaceManager.ApiGateway.dll"]
